'''
StoryLingo Simple Version 1
- Gets the book Title, Author, and Target Level from spreadsheet.
- There are 5 agents:
    1. Summary Agent
    2. Adaptation Agent to adapt the summary to the target level.
    3. Vocabulary Agent to come up with a iist of 10 words, pronunciation, definitions and examples of usage.
    4. Quiz Agent that creates a quiz from the adaptation and outputs a json with the 10 questions and answers
    5. Image Prompt Agent that suggests 5 image prompts from passages im the Adaptation and a cover image for the adapted book.
    6. Update spreadsheet with a single API call.

    * All agent outpurs are saved in the books folder.


** Observations for usage of this script:
    - Run the script
    - Go to LearnPress and create Quiz with the Adaptation as the first page of the Quiz??? and 



Next Version [2]

    - Have the an Imgage Generation Agent included to create the images from the Image Prompt Agent.
    - Create a wordpress lp_quiz with the flipbook of the story (needs to be a PDF) or it could just be post with the adaptation [images included in the right place based on the passage location]


'''

import os
import time
import json
from datetime import datetime

from google.oauth2.credentials import Credentials
from google.oauth2 import service_account
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow

from googleapiclient.discovery import build
from groq import Groq

# Read configuration from file
config_file = 'config/config.json'
if not os.path.exists(config_file):
    print(f"Configuration file '{config_file}' not found.")
    exit(1)

with open(config_file, 'r') as f:
    config = json.load(f)

SPREADSHEET_ID = config['spreadsheet_id']
GROQ_API_KEY = config['groq_api_key']

# Initialize Groq client
groq_client = Groq(api_key= GROQ_API_KEY)
LLM_MODEL = "llama-3.1-70b-versatile"

# Google Sheets setup
SCOPES = ['https://www.googleapis.com/auth/spreadsheets']


def get_google_sheets_service():
    #creds = Credentials.from_authorized_user_file('token.json', SCOPES)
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
    
    return build('sheets', 'v4', credentials=creds)

def read_spreadsheet(service):
    sheet = service.spreadsheets()
    result = sheet.values().get(spreadsheetId=SPREADSHEET_ID, range='A:H').execute()
    return result.get('values', [])

def update_spreadsheet(service, row, date):
    body = {
        'values': [[True, date]]
    }
    service.spreadsheets().values().update(
        spreadsheetId=SPREADSHEET_ID,
        range=f'A{row}:B{row}',
        valueInputOption='USER_ENTERED',
        body=body
    ).execute()

def prepare_spreadsheet_update(row, date):
    return {
        'range': f'A{row}:B{row}',
        'values': [[True, date]]
    }

def batch_update_spreadsheet(service, updates):
    body = {
        'valueInputOption': 'USER_ENTERED',
        'data': updates
    }
    service.spreadsheets().values().batchUpdate(
        spreadsheetId=SPREADSHEET_ID,
        body=body
    ).execute()

def create_summary(title, author):
    prompt = f"""
    Create a summary of the book "{title}" by {author}. Avoid using a third-person descriptive view.
    Write in the same style as the original book. Make as long as possible!
    """
    response = groq_client.chat.completions.create(
        model=LLM_MODEL,
        max_tokens=3000,
        messages=[{"role": "user", "content": prompt}]
    )
    return response.choices[0].message.content

def adapt_to_cefr(summary, level):
    
    system_prompt = '''
         
    '''
    
    prompt = f"""
    Adapt the following summary to CEFR level {level}. Adjust vocabulary and structures accordingly:

    {summary}
    """
    response = groq_client.chat.completions.create(
        model=LLM_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt}
            ]
    )
    return response.choices[0].message.content

def create_vocabulary_list(adaptation, level):
    
    system_prompt = f'''
        ## Instructions
        
        - Find in the user prompt 10 words, verbs, and expressions relevant for {level} students of English.
        - Rewrite each choice wrapped in '**' symbols, and add the pronunciation headed by the appropriate term for pronunciation, definition, an example sentence to it and an emoji. Do not skip a line between the entry and information provided. The Response should only include the vocabulary! Output as a code script and skip a line for every entry.
        - Output only with what is requested here, nothing else.

        ## Output format

                *[WORD HERE]*
                Pronunciation: [Pronunciation here]
                Definition: [Definition here]
                Sentence: [Sentence from the adaptation]
    
    '''

    prompt = f'''
        {adaptation}
    '''

    response = groq_client.chat.completions.create(
        model=LLM_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt}]
    )

    return response.choices[0].message.content

def create_quiz(adaptation):
    
    system_prompt = '''
        Create a 10-question multiple-choice vocabulary quiz in JSON format based on the provided text.

        ## Important
            - Response should only contain the vocabulary quiz JSON
            - Do not respond with a "Here is..." sentence.
            - Respond only with the quiz!
            - Randomize the answer options.

        ## Very Important!
            - Make sure the answers are correct!
            - Output only one set of 10 questions
        
        ### JSON format
            {
                "questions":[
                    {
                        "question":"question 1",
                        "options":{
                            "1":"option 1 text",
                            "2":"option 2 text",
                            "3":"option 3 text",
                            "4":"option 4 text"
                        },
                        "correct":"correct option number"
                    },
                    ...
                    {
                        "question":"question 10",
                        "options":{
                            "1":"option 1 text",
                            "2":"option 2 text",
                            "3":"option 3 text",
                            "4":"option 4 text"
                        },
                        "correct":"correct option number"
                    }
                ]
            }
    '''

    
    prompt = f"""
    

    {adaptation}

    O

    """
    response = groq_client.chat.completions.create(
        model=LLM_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt}]
    )
    return response.choices[0].message.content

def create_image_prompts(adaptation):
    
    system_prompt = '''
        You are a Stable Diffusion 3 Image Generator Prompt specialist. You will come up with prompts based on the Jim Lee's Western Comic Art Style.
        Come up with a book cover prompt based on the whole adaptation and 5 prompts based on passages from the adaptation.
    '''
    
    prompt = f"""
    Select 5 passages from the following adaptation and create image generation prompts:

    {adaptation}

    Output only the image generation prompts, one per line.
    """
    response = groq_client.chat.completions.create(
        model=LLM_MODEL,
        max_tokens = 4000,
        temperature = 0.3,
        messages=[
            {"role": "user", "content": system_prompt},
            {"role": "user", "content": prompt}
            ]
    )
    return response.choices[0].message.content

def save_to_file(content, folder, filename):
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, filename), 'w', encoding='utf-8') as f:
        f.write(content)

def main():
    service = get_google_sheets_service()
    rows = read_spreadsheet(service)

    updates = []
    current_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    for i, row in enumerate(rows[1:], start=2):  # Skip header, start from second row
        done, _, title, author, url, _, level = row
        
        if done.lower() == 'true':
            continue

        print(f"Processing: {title} by {author}")

        folder_name = f'{title}_{author}_{level}'

        summary = create_summary(title, author)
        save_to_file(summary, f'books/{folder_name}', f"{title}_{author}_1_summary.md")
        print("Clearing Token Limit - wait 65 seconds")
        time.sleep(65)

        adaptation = adapt_to_cefr(summary, level)
        save_to_file(adaptation, f'books/{folder_name}', f"{title}_{author}_2_adapted_{level}.md")
        print("Clearing Token Limit - wait 65 seconds")
        time.sleep(65)

        vocabulary = create_vocabulary_list(adaptation,level)
        save_to_file(vocabulary, f'books/{folder_name}', f"{title}_{author}_3_vocabulary_{level}.md")
        print("Clearing Token Limit - wait 65 seconds")
        time.sleep(65)

        quiz = create_quiz(adaptation)
        save_to_file(quiz, f'books/{folder_name}', f"{title}_{author}_4_quiz.py")
        print("Clearing Token Limit - wait 65 seconds")
        time.sleep(65)

        image_prompts = create_image_prompts(adaptation)
        save_to_file(image_prompts, f'books/{folder_name}', f"{title}_{author}_5_imageprompts.txt")
        print("Clearing Token Limit - wait 65 seconds")
        time.sleep(65)
        
        updates.append(prepare_spreadsheet_update(i, current_date))

        print(f"Completed processing: {title}")

        if i!=len(rows): #Wait extra 65 seconds if it nor the last title to process
            print("Clearing Initital Token Limit - wait 65 seconds")
            time.sleep(65)
    
    # Perform batch update
    if updates:
        batch_update_spreadsheet(service, updates)

if __name__ == "__main__":
    main()