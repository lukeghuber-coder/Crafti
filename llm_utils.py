import os
import time
import json
from google.api_core.exceptions import ResourceExhausted
import google.generativeai as genai
from bs4 import BeautifulSoup
from pypdf import PdfReader

def minify_html_for_llm(html_content):
    soup = BeautifulSoup(html_content, 'html.parser')
    
    # 1. Get visible text
    visible_text = soup.get_text(separator='\n', strip=True)
    
    # 2. Get hidden JSON data (where options usually live in DoorDash/Toast)
    json_data = []
    for script in soup.find_all('script'):
        type_attr = script.get('type', '').lower()
        id_attr = script.get('id', '').lower()
        if 'json' in type_attr or 'next_data' in id_attr or 'remix' in id_attr:
            if script.string:
                json_data.append(script.string.strip())
                
    combined = visible_text + "\n\n--- HIDDEN DATA ---\n\n" + "\n\n".join(json_data)
    return combined

def extract_text_from_pdf(pdf_file):
    reader = PdfReader(pdf_file)
    text = ""
    for page in reader.pages:
        text += page.extract_text() + "\n"
    return text

def parse_menu_with_llm(text_content):
    import streamlit as st
    try:
        api_key = st.secrets["GEMINI_API_KEY"]
    except KeyError:
        api_key = os.getenv("GEMINI_API_KEY")
        
    if not api_key or api_key == "YOUR_API_KEY_HERE":
        raise ValueError("GEMINI_API_KEY is not set. Please add it to .streamlit/secrets.toml")
    
    genai.configure(api_key=api_key)
    
    model = genai.GenerativeModel('gemini-2.5-flash')
    
    # Protect API Quota: Cap at 150,000 characters (approx 35k tokens)
    text_content = text_content[:150000]
    
    prompt = """
    You are an expert data extractor. I am providing you with the text of a restaurant menu.
    Please extract all the food and drink items from this menu and return them as a JSON array.
    
    CRITICAL: Every single item MUST have exactly these five keys: "Category", "Item", "Description", "Price", and "Options".
    
    - "Category": Look at the headings or sections in the provided menu text and assign the item to that exact section (e.g. "Signature Salads", "Main Courses", "Beverages"). If there are no clear headings, infer a standard category (e.g. "Entree", "Salad", "Soup", "Drink"). Do not leave this blank.
    - "Item": The name of the dish or drink.
    - "Description": A brief description of the item (if available, otherwise an empty string).
    - "Price": The price of the item as a string (if available, otherwise an empty string).
    - "Options": If the item requires the user to make choices (e.g. "Choose your protein", "Pick 2 sides", "Select your size"), provide a list of those options. Each option must have "OptionName" (string) and "Choices" (array of strings). If an item says "Pick 3 meats", create 3 separate options (Meat 1, Meat 2, Meat 3). If there are no options, return an empty array `[]`.
    
    EXAMPLE OUTPUT FORMAT:
    [
      {
        "Category": "Combos",
        "Item": "Meat Trio",
        "Description": "Choose any 3 of our smoked meats. Comes with 2 sides.",
        "Price": "$24.00",
        "Options": [
          {"OptionName": "Meat 1", "Choices": ["Brisket", "Pulled Pork", "Sausage", "Ribs"]},
          {"OptionName": "Meat 2", "Choices": ["Brisket", "Pulled Pork", "Sausage", "Ribs"]},
          {"OptionName": "Meat 3", "Choices": ["Brisket", "Pulled Pork", "Sausage", "Ribs"]},
          {"OptionName": "Side 1", "Choices": ["Mac & Cheese", "Coleslaw", "Beans"]},
          {"OptionName": "Side 2", "Choices": ["Mac & Cheese", "Coleslaw", "Beans"]}
        ]
      },
      {
        "Category": "Beverages",
        "Item": "Iced Latte",
        "Description": "Espresso with milk over ice",
        "Price": "$4.50",
        "Options": [
          {"OptionName": "Milk Choice", "Choices": ["Whole", "Skim", "Oat", "Almond"]}
        ]
      }
    ]
    
    Return ONLY valid JSON. Do not include any markdown formatting like ```json ... ```. Just the raw JSON array.
    """
    
    generation_config = genai.types.GenerationConfig(
        response_mime_type="application/json",
    )
    
    for attempt in range(3):
        try:
            response = model.generate_content(prompt + "\n\nMENU TEXT:\n" + text_content, generation_config=generation_config)
            break
        except ResourceExhausted as e:
            if attempt == 2:
                raise ValueError("API Quota exceeded: Too many requests sent at once. Please wait 1 minute before trying again.") from e
            time.sleep(10) # Wait 10 seconds before retrying to clear the burst limit
    
    response_text = response.text.strip()
    
    # Strip markdown if the model still outputs it
    if response_text.startswith("```json"):
        response_text = response_text[7:]
    if response_text.startswith("```"):
        response_text = response_text[3:]
    if response_text.endswith("```"):
        response_text = response_text[:-3]
        
    response_text = response_text.strip()
    
    try:
        parsed_items = json.loads(response_text)
        return parsed_items
    except json.JSONDecodeError as e:
        raise ValueError(f"Failed to parse LLM response as JSON. Response was: {response_text}") from e
