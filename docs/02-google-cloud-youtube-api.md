# 02. Google Cloud project and YouTube API access

Goal: a refresh token that lets the pipeline upload to the channel without a login prompt.

1. Open https://console.cloud.google.com and sign in with the Google account that owns the channel.
2. Create a project named `youtube-automation`.
3. Go to **APIs & Services > Library**. Enable **YouTube Data API v3** and **YouTube Analytics API**.
4. Go to **Google Auth Platform > Branding** (OAuth consent screen). Choose **External**. App name `youtube-automation`, your email as support and developer contact.
5. Go to **Audience**. Click **Publish app** so the status is **In production**.
   Testing mode refresh tokens expire after 7 days. Production mode without verification is fine for your own account; you see an "unverified app" warning once.
6. Go to **Clients > Create client**. Type **Web application**.
   Add authorized redirect URI `https://developers.google.com/oauthplayground`.
   Save the Client ID and Client secret.
7. Open https://developers.google.com/oauthplayground.
   Click the gear icon, tick **Use your own OAuth credentials**, paste Client ID and secret.
8. In **Step 1**, paste these scopes, separated by spaces, then click **Authorize APIs**:
   `https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly https://www.googleapis.com/auth/yt-analytics.readonly`
   When Google asks which account or channel, pick the channel account.
9. In **Step 2**, click **Exchange authorization code for tokens**. Copy the **Refresh token**.
10. In GitHub: repository **Settings > Secrets and variables > Actions > New repository secret**. Add:
    - `YOUTUBE_CLIENT_ID`
    - `YOUTUBE_CLIENT_SECRET`
    - `YOUTUBE_REFRESH_TOKEN`
    - `ELEVENLABS_API_KEY` (ElevenLabs: profile > API Keys > Create)

Never paste these values into chat, issues, or committed files.
