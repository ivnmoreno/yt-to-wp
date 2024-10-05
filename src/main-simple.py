import os
import math
from google.oauth2.credentials import Credentials
from google.oauth2 import service_account
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from pymongo import MongoClient
from groq import Groq
from datetime import datetime
import time

API_KEY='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'

# Models
LLM_MODEL = 'llama-3.1-70b-versatile'

# Google Sheets API setup
SCOPES = ['https://www.googleapis.com/auth/spreadsheets']

def get_google_sheet_data(spreadsheet_id):
    creds = None
    # First, try to use service account
    if os.path.exists('myreadfrompython-5af5e7d69cd6.json'):
        creds = service_account.Credentials.from_service_account_file(
            'myreadfrompython-5af5e7d69cd6.json', scopes=SCOPES)
    else:
        # If service account file doesn't exist, use OAuth 2.0
        if os.path.exists('token.json'):
            creds = Credentials.from_authorized_user_file('token.json', SCOPES)
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(
                    'client_secret_324291552666-lkrn7df2ic82obbq0stfvcmt1l9ugvg8.apps.googleusercontent.com.json', SCOPES)
                creds = flow.run_local_server(port=0)
            with open('token.json', 'w') as token:
                token.write(creds.to_json())

    if not creds:
        raise ValueError("Unable to obtain valid credentials. Please ensure you have either a valid 'service_account.json' or 'credentials.json' file.")

    service = build('sheets', 'v4', credentials=creds)
    sheet = service.spreadsheets()
    
    # Get all data from the first sheet
    sheet_metadata = sheet.get(spreadsheetId=spreadsheet_id).execute()
    properties = sheet_metadata.get('sheets')[0].get('properties')
    sheet_name = properties.get('title')
    row_count = properties.get('gridProperties').get('rowCount')
    col_count = properties.get('gridProperties').get('columnCount')
    
    range_name = f'{sheet_name}!A1:{chr(64+col_count)}{row_count}'
    
    result = sheet.values().get(spreadsheetId=spreadsheet_id,
                                range=range_name).execute()

    print(result.get('values', []))                            
    return result.get('values', []), service

def get_mongodb_data(connection_string, database_name, collection_name):
    client = MongoClient(connection_string)
    db = client[database_name]
    collection = db[collection_name]
    return list(collection.find())

def divide_into_equal_chunks(text, num_chunks):
    words = text.split()
    total_words = len(words)
    words_per_chunk = math.ceil(total_words / num_chunks)
    
    chunks = []
    for i in range(0, total_words, words_per_chunk):
        chunk = ' '.join(words[i:i + words_per_chunk])
        chunks.append(chunk)
    
    # If we have more chunks than needed (due to rounding), combine the last ones
    while len(chunks) > num_chunks:
        chunks[-2] += ' ' + chunks[-1]
        chunks.pop()
    
    return chunks

def process_story(title, author, level, age_group):
    # Initialize Groq client
    groq_client = Groq(api_key=API_KEY)

    # Summary Agent
    summary_system_prompt = f""
    summary_prompt = f"Provide a summary, language for {level} readers, of the book '{title}' by {author}."
    
    summary_response = groq_client.chat.completions.create(
                    messages=[
                        {"role": "system", "content": summary_system_prompt},
                        {"role": "user", "content": summary_prompt}
                    ],
                    model=LLM_MODEL,
                    temperature=0.1,
                    max_tokens=5000
                )
    summary = summary_response.choices[0].message.content
    
    # Divide summary into chunks
    #chunks = divide_into_equal_chunks(summary, max(1, len(summary) // 500))
    #print(f'Divided into {len(chunks)} chunks')
    
    # Vocabulary Definition Agent
    chapters = []
    for i, chunk in enumerate(chunks, 1):
        print(f'Waiting 62 seconds to process chunk #{i}')
        time.sleep(62)
        chaoter_system_prompt = f""
        chapter_prompt = f"Write a chapter for a {level} level {age_group} English learner based on this summary chunk:\n\n{chunk}\n\nProvide a chapter title, and create the chapter content."
        chapter_response = groq_client.chat.completions.create(
                    messages=[
                        {"role": "system", "content": chaoter_system_prompt},
                        {"role": "user", "content": chapter_prompt}
                    ],
                    model=LLM_MODEL,
                    temperature=0.1,
                    max_tokens=5000
                )
        chapters.append(chapter_response.choices[0].message.content)
        joined_chapters = ''.join(chapters)
        print(joined_chapters)

    # Refining Agent
    print('Waiting 70 seconds to refine')
    time.sleep(70)
    refining_prompt = f"Refine and polish the following story for {level} level {age_group} English learners:\n\n{''.join(chapters)}"
    refining_response = groq_client.chat.completions.create(
        messages=[{"role": "user", "content": refining_prompt}],
        model=LLM_MODEL
    )
    refined_story = refining_response.choices[0].message.content

    return refined_story

def save_story_to_md(title, author, story, level):
    filename = f"{title.replace(' ', '_')}_{author.replace(' ', '_')}_{level.replace(' ', '_')}.md"
    with open(f'books/{filename}', 'w', encoding='utf-8') as f:
        f.write(f"# {title}\n\nBy {author}\n\n{story}")

def update_data_source(service, spreadsheet_id, row_index, processed=True):
    sheet = service.spreadsheets()
    range_name = f'Sheet1!A{row_index}:B{row_index}'
    values = [
        ['TRUE', datetime.now().strftime("%Y-%m-%d %H:%M:%S")]
    ]
    body = {
        'values': values
    }
    result = sheet.values().update(
        spreadsheetId=spreadsheet_id, range=range_name,
        valueInputOption='USER_ENTERED', body=body).execute()
    print(f"{result.get('updatedCells')} cells updated.")

def main():
    # Ask user for data source
    source = input("Choose data source (1 for Google Sheets, 2 for MongoDB): ")

    if source == '1':
        spreadsheet_id = '1Xfg4vR92BTSkdn-5asN3DWm5L5KyK8QTYw9Ld9NFZr4'
        data, service = get_google_sheet_data(spreadsheet_id)
    elif source == '2':
        connection_string = input("Enter MongoDB connection string: ")
        database_name = input("Enter database name: ")
        collection_name = input("Enter collection name: ")
        data = get_mongodb_data(connection_string, database_name, collection_name)
    else:
        print("Invalid choice. Exiting.")
        return

    for i, row in enumerate(data[1:], start=2):  # Start enumeration from 2 to account for header row
        if row[0] != 'TRUE':  # Check if not processed
            title, author, url, level, age_group = row[2:7]
            print(f"Processing: {title} by {author}")
            try:
                story = process_story(title, author, level, age_group)
                save_story_to_md(title, author, story, level)
                if source == '1':
                    update_data_source(service, spreadsheet_id, i)
                else:
                    # Update MongoDB (implement this part if needed)
                    pass
                print(f"Completed: {title} by {author}")
            except Exception as e:
                print(f"Error processing {title} by {author}: {e}")
        else:
            print(f"Skipping already processed or invalid row: {row}")

    print("All stories processed successfully.")

if __name__ == "__main__":
    main()