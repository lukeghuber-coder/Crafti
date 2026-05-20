import streamlit as st
import os
import requests
from bs4 import BeautifulSoup
from db import add_menu, get_all_menus, delete_menu, update_menu_url
from llm_utils import extract_text_from_pdf, parse_menu_with_llm, minify_html_for_llm
from ui_components import render_header, require_admin_login

st.set_page_config(page_title="Admin: Menu Upload", page_icon="⚙️", layout="wide", initial_sidebar_state="collapsed")
render_header()
producer_username = require_admin_login()

st.title("⚙️ Admin: Menu Upload")

st.markdown("Upload a restaurant menu to parse and save it to the database.")

restaurant_name = st.text_input("Restaurant Name", placeholder="e.g., Sweetgreen")



tab1, tab2, tab3 = st.tabs(["Upload File (PDF/HTML)", "Paste Text", "From URL"])

menu_text = ""

with tab1:
    st.info("💡 **Pro Tip for DoorDash:** DoorDash blocks 'Save Page As'. Instead: Right-click the page -> **Inspect**. Scroll to the very top, right-click `<html>` -> **Copy** -> **Copy outerHTML**. Paste that into a blank TextEdit/Notepad file, save as `.html`, and upload it!")
    uploaded_file = st.file_uploader("Upload Menu File", type=["pdf", "html"])
    if uploaded_file is not None:
        try:
            if uploaded_file.name.endswith(".pdf"):
                menu_text = extract_text_from_pdf(uploaded_file)
                st.success("PDF extracted successfully!")
            elif uploaded_file.name.endswith(".html"):
                raw_html = uploaded_file.getvalue().decode("utf-8")
                menu_text = minify_html_for_llm(raw_html)
                st.success("HTML code minified and extracted successfully!")
        except Exception as e:
            st.error(f"Error reading file: {e}")

with tab2:
    pasted_text = st.text_area("Paste Menu Text", height=200)
    if pasted_text:
        menu_text = pasted_text

with tab3:
    st.info("We now use an advanced web reader to bypass blocks and pull menus directly from any website, even complex ones!")
    url_input = st.text_input("Website URL", placeholder="https://example.com/menu")
    if url_input:
        # Automatically prepend https:// if missing
        if not url_input.startswith('http://') and not url_input.startswith('https://'):
            url_input = 'https://' + url_input
            
        try:
            with st.spinner("Fetching website content..."):
                headers = {'User-Agent': 'Mozilla/5.0'}
                # Use Jina Reader to render JS and extract clean markdown
                jina_url = f"https://r.jina.ai/{url_input}"
                response = requests.get(jina_url, headers=headers)
                
                if response.status_code != 200:
                    st.error(f"The web reader could not access that URL (Error {response.status_code}). Please verify the link is correct and publicly accessible.")
                else:
                    menu_text = response.text
                    st.success("Website content fetched successfully! Click 'Extract Items with AI' below.")
        except Exception as e:
            st.error(f"Error fetching URL: {e}")

if st.button("Extract Items with AI", type="primary"):
    if not restaurant_name:
        st.warning("Please enter a restaurant name.")
    elif not menu_text:
        st.warning("Please provide menu text via PDF, Text Input, or URL.")
    else:
        with st.spinner("Parsing menu with Gemini..."):
            try:
                parsed_items = parse_menu_with_llm(menu_text)
                if not parsed_items:
                    st.error("The AI could not find any menu items. The website might be empty, requiring JavaScript, or blocking access. Try pasting the text manually.")
                else:
                    st.session_state['parsed_items'] = parsed_items
                    st.session_state['restaurant_name'] = restaurant_name
                    st.success(f"Menu parsed successfully! Found {len(parsed_items)} items.")
            except Exception as e:
                st.error(f"Error parsing menu: {e}")

if 'parsed_items' in st.session_state:
    st.subheader("Preview & Edit Menu Options")
    st.markdown("The AI extracted these items. If any items are missing complex options (e.g., 'Pick 3 Meats' hidden behind a DoorDash pop-up), you can easily add them manually below before saving!")
    
    if not st.session_state['parsed_items']:
        st.warning("No items to preview.")
    else:
        for idx, item in enumerate(st.session_state['parsed_items']):
            with st.expander(f"{item.get('Item', 'Unnamed Item')} - {item.get('Price', '')}"):
                st.write(f"**Description:** {item.get('Description', 'None')}")
                st.write(f"**Category:** {item.get('Category', 'Uncategorized')}")
                
                options = item.setdefault("Options", [])
                if options:
                    st.write("**Current Options:**")
                    for opt_idx, opt in enumerate(options):
                        st.markdown(f"- **{opt.get('OptionName')}**: {', '.join(opt.get('Choices', []))}")
                
                # Editor UI to add a new option
                st.markdown("---")
                st.markdown("**Add an Option:**")
                col1, col2 = st.columns(2)
                with col1:
                    new_opt_name = st.text_input("Option Name (e.g. 'Pick 1 Meat')", key=f"opt_name_{idx}")
                with col2:
                    new_opt_choices = st.text_input("Choices (comma separated, e.g. 'Chicken, Beef, Tofu')", key=f"opt_choices_{idx}")
                
                if st.button(f"Add Option to {item.get('Item')}", key=f"add_opt_{idx}"):
                    if new_opt_name and new_opt_choices:
                        choices_list = [c.strip() for c in new_opt_choices.split(",") if c.strip()]
                        st.session_state['parsed_items'][idx]["Options"].append({
                            "OptionName": new_opt_name,
                            "Choices": choices_list
                        })
                        st.success(f"Added '{new_opt_name}'!")
                        st.rerun()
                    else:
                        st.error("Please provide both a name and choices.")
                        
        st.divider()
        if st.button("Save Menu to Database", type="primary", use_container_width=True):
            try:
                add_menu(producer_username, st.session_state['restaurant_name'], st.session_state['parsed_items'])
                st.success(f"Menu for {st.session_state['restaurant_name']} saved!")
                del st.session_state['parsed_items']
                del st.session_state['restaurant_name']
                st.rerun()
            except Exception as e:
                st.error(f"Database error: {e}")

st.divider()

st.subheader("🗑️ Manage Saved Menus")
menus = get_all_menus(producer_username)

if not menus:
    st.info("No menus saved yet.")
else:
    for m in menus:
        st.markdown(f"**{m['restaurant_name']}** ({len(m['parsed_items'])} items)")
        
        col1, col2 = st.columns([3, 1])
        with col1:
            # URL input
            current_url = m.get('restaurant_url', '')
            new_url = st.text_input("Restaurant Full Menu URL", value=current_url, key=f"url_{m['id']}", placeholder="https://...")
        with col2:
            st.markdown("<br>", unsafe_allow_html=True)
            if st.button("Update Link", key=f"btn_url_{m['id']}", use_container_width=True):
                update_menu_url(m['id'], producer_username, new_url)
                st.success("Link updated!")
                
        if st.button("Delete Menu", key=f"del_{m['id']}", type="primary"):
            delete_menu(m['id'], producer_username)
            st.success(f"Deleted {m['restaurant_name']}!")
            st.rerun()
        st.divider()
