""" Parses the downloaded email.
Extracts things such as:
Sender
Subject
Received date
Plain-text body
HTML body
Attachment information
 """

import os
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']

def get_service():
    creds = None
    if os.path.exists("token.json"):
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
            creds = flow.run_local_server(port=0)  # opens browser for consent
        with open("token.json", "w") as f:
            f.write(creds.to_json())
    return build("gmail", "v1", credentials=creds)


def main():
    """Demonstrates email parsing"""
    service = get_service()
    # Call the Gmail API to fetch INBOX
    results = service.users().messages().list(userId='me', labelIds=['INBOX'], maxResults=5, q='label:opportunities').execute() #searching by label for now; might need to change
    messages = results.get('messages', [])

    if not messages:
        print('No messages found.')
    else:
        print('Messages:')
        for message in messages:
            msg = service.users().messages().get(userId='me', id=message['id'], format='full').execute()
            headers = {header['name']: header['value'] for header in msg['payload']['headers']}
            print(f"Message snippet: {msg['snippet']}")
            print(f"Sender: {headers.get('From', 'Unknown')}")
            print(f"Subject: {headers.get('Subject', 'No subject')}")
            print(f"Received date: {headers.get('Date', 'Unknown')}")
            print(f"Plain-text body: {msg['snippet']}")  # simplified for testing; change to actual body extraction logic

main()
        