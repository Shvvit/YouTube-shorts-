#!/usr/bin/env python3
"""Uruchom RAZ lokalnie, żeby dostać YT_REFRESH_TOKEN.

pip install google-auth-oauthlib
Potrzebny plik client_secret.json (OAuth client typu "Desktop app" z Google Cloud).
"""
from google_auth_oauthlib.flow import InstalledAppFlow

flow = InstalledAppFlow.from_client_secrets_file(
    "client_secret.json", scopes=["https://www.googleapis.com/auth/youtube.upload"]
)
creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
print("\nYT_CLIENT_ID     =", creds.client_id)
print("YT_CLIENT_SECRET =", creds.client_secret)
print("YT_REFRESH_TOKEN =", creds.refresh_token)
