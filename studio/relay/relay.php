<?php
// Studio relay: a meeting point on ordinary shared web hosting (PHP 7.4+, no database, no shell).
//
// The controller stays on the owner's PC (it needs the local models). That PC and every worker PC only connect
// OUT to this file, so no router, port or tunnel is needed. Every HTTP request a worker or a browser sends here is
// stored as a file; the controller collects it (long polling with the relay key), answers it from its own server,
// and posts the answer back in chunks; this file then returns that answer to the waiting client.
//
// Made by `python -m studio relay-setup`, which writes the key below. Upload this file and the .htaccess next to it
// into an empty folder or subdomain of the host. Request files live in ./relay-data (closed to the web by the
// .htaccess files) and are deleted after each answer, or after 10 minutes at the latest.
// The relay does not check worker or admin tokens itself: it passes them on, and the controller checks them.

const RELAY_KEY = '__RELAY_KEY__';
const WAIT_CLIENT = 25;      // seconds a client waits for the controller to start answering
const WAIT_POLL = 20;        // seconds the controller's poll waits for a request
const MAX_AGE = 600;         // seconds before stale files are removed

@set_time_limit(0);
ignore_user_abort(true);
$D = __DIR__ . '/relay-data';
foreach (['req', 'claim', 'resp'] as $s) { if (!is_dir("$D/$s")) { @mkdir("$D/$s", 0700, true); } }
if (!file_exists("$D/.htaccess")) {
    @file_put_contents("$D/.htaccess", "<IfModule mod_authz_core.c>\nRequire all denied\n</IfModule>\n<IfModule !mod_authz_core.c>\nDeny from all\n</IfModule>\n");
}

function hdr($name) {
    $k = 'HTTP_' . strtoupper(str_replace('-', '_', $name));
    if (isset($_SERVER[$k])) return $_SERVER[$k];
    if (isset($_SERVER['REDIRECT_' . $k])) return $_SERVER['REDIRECT_' . $k];
    if (function_exists('getallheaders')) { foreach (getallheaders() as $h => $v) { if (strcasecmp($h, $name) === 0) return $v; } }
    return null;
}
function out($code, $body, $type = 'application/json') {
    http_response_code($code);
    header('Content-Type: ' . $type);
    header('Cache-Control: no-store');
    echo is_string($body) ? $body : json_encode($body);
    exit;
}
function sid($s) { return preg_match('/^[a-f0-9]{32}$/', (string)$s) ? $s : null; }
function cleanup($D) {
    if (mt_rand(1, 20) !== 1) return;
    foreach (['req', 'claim', 'resp'] as $s) {
        foreach (glob("$D/$s/*") ?: [] as $f) { if (@filemtime($f) < time() - MAX_AGE) { @unlink($f); } }
    }
}

// path of this request below the folder of this file (works in a folder and in a subdomain root)
$sn = isset($_SERVER['SCRIPT_NAME']) ? $_SERVER['SCRIPT_NAME'] : '';
$base = basename($sn) === basename(__FILE__) ? rtrim(str_replace('\\', '/', dirname($sn)), '/') : '';
$uri = parse_url($_SERVER['REQUEST_URI'], PHP_URL_PATH);
$path = ($base !== '' && substr($uri, 0, strlen($base)) === $base) ? substr($uri, strlen($base)) : $uri;
if (substr($path, 0, 10) === '/relay.php') { $path = substr($path, 10); }
if ($path === '' || $path === false) { $path = '/'; }
$query = isset($_SERVER['QUERY_STRING']) ? $_SERVER['QUERY_STRING'] : '';
$method = $_SERVER['REQUEST_METHOD'];
cleanup($D);

// ---------------- controller side ----------------
if (substr($path, 0, 9) === '/__relay/') {
    $key = (string)hdr('X-Relay-Key');
    if (RELAY_KEY === '' || strpos(RELAY_KEY, '__') === 0 || !hash_equals(RELAY_KEY, $key)) { out(401, ['error' => 'relay key']); }
    $op = substr($path, 9);
    if ($op === 'ping') { out(200, ['ok' => true, 'php' => PHP_VERSION, 'post_max' => ini_get('post_max_size'), 'time' => time()]); }
    if ($op === 'poll') {
        $end = microtime(true) + WAIT_POLL;
        do {
            $files = glob("$D/req/*.json") ?: [];
            sort($files);
            foreach ($files as $f) {
                $rid = basename($f, '.json');
                if (@rename($f, "$D/claim/$rid.json")) {   // atomic: one poller gets it
                    $info = json_decode(file_get_contents("$D/claim/$rid.json"), true);
                    $info['id'] = $rid;
                    out(200, ['request' => $info]);
                }
            }
            usleep(150000);
        } while (microtime(true) < $end);
        out(200, ['request' => null]);
    }
    $rid = sid(isset($_GET['id']) ? $_GET['id'] : '');
    if (!$rid) { out(400, ['error' => 'id']); }
    if ($op === 'body') {
        $f = "$D/claim/$rid.body";
        header('Content-Type: application/octet-stream');
        if (is_file($f)) { readfile($f); }
        exit;
    }
    if ($op === 'respond') {   // chunk n of the answer; status and headers come with chunk 0; done with the last
        $n = (int)(isset($_GET['n']) ? $_GET['n'] : 0);
        if ($n === 0) { file_put_contents("$D/resp/$rid.meta", (string)hdr('X-Relay-Meta')); }
        $in = fopen('php://input', 'rb');
        $o = fopen("$D/resp/$rid.body", $n === 0 ? 'wb' : 'ab');
        stream_copy_to_stream($in, $o);
        fclose($o);
        if (!empty($_GET['last'])) { touch("$D/resp/$rid.done"); @unlink("$D/claim/$rid.json"); @unlink("$D/claim/$rid.body"); }
        out(200, ['ok' => true]);
    }
    out(404, ['error' => 'unknown relay operation']);
}

// ---------------- client side (workers, browsers) ----------------
$id = bin2hex(random_bytes(16));
$keep = [];
foreach (['Authorization', 'X-Worker-Token', 'Content-Type', 'Cookie', 'Accept'] as $h) {
    $v = hdr($h);
    if ($v !== null && $v !== '') { $keep[$h] = $v; }
}
// the real client address goes last, where the controller reads it (a client cannot fake the last entry)
$xff = (string)hdr('X-Forwarded-For');
$keep['X-Forwarded-For'] = ($xff !== '' ? $xff . ', ' : '') . (isset($_SERVER['REMOTE_ADDR']) ? $_SERVER['REMOTE_ADDR'] : '');
$body = file_get_contents('php://input');
file_put_contents("$D/claim/$id.body.tmp", $body);
rename("$D/claim/$id.body.tmp", "$D/claim/$id.body");
file_put_contents("$D/req/$id.tmp", json_encode(['method' => $method, 'path' => $path, 'query' => $query, 'headers' => $keep,
                                                 'size' => strlen($body), 'ts' => time()]));
rename("$D/req/$id.tmp", "$D/req/$id.json");

// Wait for the answer. A big answer arrives in chunks over the owner's (slow) upload: keep waiting while it grows.
$start = microtime(true);
while (!is_file("$D/resp/$id.done")) {
    clearstatcache();
    $growing = is_file("$D/resp/$id.body") && filemtime("$D/resp/$id.body") > time() - 60;
    if (!$growing && microtime(true) - $start > WAIT_CLIENT) {
        @unlink("$D/req/$id.json"); @unlink("$D/claim/$id.body");
        out(504, ['error' => 'controller did not answer (is the studio controller running and connected to the relay?)']);
    }
    usleep(100000);
}
$meta = json_decode((string)@file_get_contents("$D/resp/$id.meta"), true) ?: [];
http_response_code(isset($meta['status']) ? (int)$meta['status'] : 502);
foreach ((isset($meta['headers']) ? $meta['headers'] : []) as $pair) {
    if (preg_match('/^(content-type|content-disposition|x-runtime-version|set-cookie|location|cache-control)$/i', $pair[0])) {
        header($pair[0] . ': ' . str_replace(["\r", "\n"], '', $pair[1]), false);
    }
}
header('Content-Length: ' . filesize("$D/resp/$id.body"));
readfile("$D/resp/$id.body");
@unlink("$D/resp/$id.body"); @unlink("$D/resp/$id.meta"); @unlink("$D/resp/$id.done");
