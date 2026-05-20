import streamlit as st
import datetime
from db import get_all_menus, set_schedule, get_schedule, delete_schedule, update_schedule_crew
from ui_components import render_header, require_admin_login

st.set_page_config(page_title="Admin: Scheduling", page_icon="📅", layout="wide", initial_sidebar_state="collapsed")
render_header()
producer_username = require_admin_login()

st.title("📅 Admin: Scheduling")
st.markdown("Assign a restaurant menu to a specific production date.")

# Show the custom URL to share with the crew
host_url = st.query_params.get("host", "http://localhost:8501") 
custom_url = f"{host_url}/?producer={producer_username}"
st.info(f"🔗 **Share this custom link with your crew so they can order:**\n\n[{custom_url}]({custom_url})")

menus = get_all_menus(producer_username)

if not menus:
    st.info("No menus available. Please upload a menu first.")
else:
    with st.form("schedule_form"):
        st.subheader("Assign a Menu")
        
        selected_date = st.date_input("Production Date", value=datetime.date.today())
        
        # Format menus for selectbox
        menu_options = {m["id"]: m["restaurant_name"] for m in menus}
        
        selected_menu_id = st.selectbox(
            "Select Menu",
            options=list(menu_options.keys()),
            format_func=lambda x: menu_options[x]
        )
        
        allowed_crew = st.text_area("Allowed Crew Members (optional)", placeholder="John Doe, Jane Smith, Luke Huber\nLeave blank to allow everyone.", help="Comma-separated list of names. Only these people will see this date.")
        
        submit = st.form_submit_button("Save Schedule")
        
        if submit:
            date_str = selected_date.strftime("%Y-%m-%d")
            set_schedule(date_str, producer_username, selected_menu_id, allowed_crew.strip())
            st.success(f"Successfully scheduled {menu_options[selected_menu_id]} for {date_str}!")

st.divider()

st.subheader("Current Schedule")
schedule = get_schedule(producer_username)

if not schedule:
    st.info("No menus scheduled yet.")
else:
    for item in schedule:
        col1, col2, col3 = st.columns([2, 3, 1])
        with col1:
            st.write(f"**{item['date']}**: {item['restaurant_name']}")
        with col2:
            current_crew = item.get('allowed_crew', '')
            new_crew = st.text_area("Allowed Crew Roster", value=current_crew, key=f"crew_{item['date']}", height=68, label_visibility="collapsed", placeholder="Everyone is allowed (leave blank)")
            if st.button("Update Roster", key=f"btn_crew_{item['date']}"):
                update_schedule_crew(item['date'], producer_username, new_crew.strip())
                st.success("Roster updated!")
        with col3:
            if st.button("🗑️ Delete", key=f"del_{item['date']}", use_container_width=True):
                delete_schedule(item['date'], producer_username)
                st.rerun()
