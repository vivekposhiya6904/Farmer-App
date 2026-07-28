# scripts/auth_youtube.py
import os
import sys
from google_auth_oauthlib.flow import InstalledAppFlow

# Resolve absolute paths relative to the script location (Backend root)
backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
client_secret_path = os.path.join(backend_root, 'client_secret.json')
token_path = os.path.join(backend_root, 'token.json')

SCOPES = ['https://www.googleapis.com/auth/youtube.upload']

def main():
    print("=" * 60)
    print("FARMER APP - YOUTUBE AUTHENTICATION TOOL")
    print("=" * 60)
    
    if not os.path.exists(client_secret_path):
        print(f"Error: Client secret file not found at: {client_secret_path}")
        print("Please place your 'client_secret.json' file in the Backend root directory.")
        sys.exit(1)
        
    print(f"Found client secret at: {client_secret_path}")
    print("Starting local authorization server...")
    
    flow = InstalledAppFlow.from_client_secrets_file(client_secret_path, SCOPES)
    
    try:
        # Run local server to complete OAuth consent
        creds = flow.run_local_server(
            host='localhost',
            port=8080,
            authorization_prompt_message='Please visit this URL to authorize the app: {url}',
            success_message='Authorization successful! You can close this window now.',
            open_browser=True
        )
        
        # Save token
        with open(token_path, 'w') as token_file:
            token_file.write(creds.to_json())
            
        print("=" * 60)
        print(f"SUCCESS! Credentials token saved to: {token_path}")
        print("=" * 60)
        print("The backend API can now upload community videos to YouTube.")
        
    except Exception as e:
        print(f"Authorization failed: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()
