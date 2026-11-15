# 02. Google Cloud project and YouTube API access

Goal: a refresh token that lets the pipeline upload to the channel without a login prompt.

1. Open https://console.cloud.google.com and sign in with the Google account that owns the channel.
2. Create a project named `youtube-automation`.
3. Go to **APIs & Services > Library**. Enable **YouTube Data API v3** and **YouTube Analytics API**.
4. Go to **Google Auth Platform > Branding** (OAuth consent screen). Choose **External**. Fill in:
   - App name: `youtube-automation`
   - User support email and developer contact: your email
   - Application home page: the channel URL, `https://www.youtube.com/@pricedinecono`
   - Application privacy policy link: a public privacy policy. Ours is a Google Doc in Drive `YouTube Automation/brand-assets/Priced In - Privacy Policy`, shared as "anyone with the link can view":
     `https://docs.google.com/document/d/1Nnfc6Y28u8W0JAX-hs45MjYR5t7S64MNusMRT7mk56s/view`
   - Authorized domains: add `youtube.com` and `google.com` (the console flags them as missing because the home page and privacy links use them). Save.
   Publishing in step 5 fails with "Valid app name, support email, homepage url, and privacy policy url are required" if any of these are missing.
5. Go to **Audience**. Click **Publish app** so the status is **In production**.
   Testing mode refresh tokens expire after 7 days. Production mode without verification is fine for your own account; you see an "unverified app" warning once.
6. Go to **Clients > Create client**. Type **Web application**.
   Add authorized redirect URI `https://developers.google.com/oauthplayground`.
   Save the Client ID and Client secret.
7. Open https://developers.google.com/oauthplayground.
   Click the gear icon, tick **Use your own OAuth credentials**, paste Client ID and secret.
8. In **Step 1**, paste these scopes, separated by spaces, then click **Authorize APIs**:
   `https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly https://www.googleapis.com/auth/yt-analytics.readonly https://www.googleapis.com/auth/youtube.force-ssl`
   `youtube.force-ssl` lets the pipeline edit channel settings, playlists, captions and comments.
   When Google asks which account or channel, pick the channel account.
   On "Google hasn't verified this app", click **Advanced > Go to youtube-automation (unsafe)**, then tick every permission box.
9. In **Step 2**, click **Exchange authorization code for tokens**. Copy the **Refresh token**.
10. In GitHub: repository **Settings > Secrets and variables > Actions > New repository secret**. Add:
    - `YOUTUBE_CLIENT_ID`
    - `YOUTUBE_CLIENT_SECRET`
    - `YOUTUBE_REFRESH_TOKEN`
    - `ELEVENLABS_API_KEY` (ElevenLabs: profile > API Keys > Create)

Never paste these values into chat, issues, or committed files.
