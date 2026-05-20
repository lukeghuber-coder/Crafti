import streamlit as st
from db import verify_admin, register_admin, delete_admin

def render_header():
    # CSS to color the top header bar and format the nav
    st.markdown("""
        <style>
            /* Color the Streamlit top header */
            header[data-testid="stHeader"] {
                background-color: #0A2540;
            }
            
            /* Add some spacing for the custom nav */
            .custom-nav {
                margin-bottom: 2rem;
                margin-top: -3rem;
            }
            
            /* Completely hide the default sidebar toggle button */
            [data-testid="collapsedControl"] {
                display: none;
            }
        </style>
    """, unsafe_allow_html=True)
    
    st.markdown("<div class='custom-nav'></div>", unsafe_allow_html=True)
    
    # Create the custom navigation row
    col1, col2, col3, col4, col5, col6 = st.columns([2, 2, 1.5, 1.5, 1.5, 1.5])
    
    with col1:
        st.image("crafti_logo.png", width=180)
        
    with col3:
        st.page_link("app.py", label="Crew Ordering", icon="🏠")
        
    if "admin_username" in st.session_state:
        with col4:
            st.page_link("pages/1_Admin_Menu_Upload.py", label="Menu Upload", icon="⚙️")
            
        with col5:
            st.page_link("pages/2_Admin_Scheduling.py", label="Scheduling", icon="📅")
            
        with col6:
            st.page_link("pages/4_Producer_Master_List.py", label="Master List", icon="📋")

def require_admin_login():
    if "admin_username" in st.session_state:
        # Display account controls at the top right of admin pages
        col1, col2, col3 = st.columns([6, 1, 1.5])
        with col2:
            if st.button("Logout", use_container_width=True):
                del st.session_state["admin_username"]
                st.rerun()
        with col3:
            with st.popover("Delete Account", use_container_width=True):
                st.warning("Are you sure? This will permanently delete your account, all your uploaded menus, schedules, and orders.")
                if st.button("Yes, delete my account", type="primary", use_container_width=True):
                    delete_admin(st.session_state["admin_username"])
                    del st.session_state["admin_username"]
                    st.rerun()
        return st.session_state["admin_username"]
        
    st.subheader("Admin Access Required")
    tab1, tab2 = st.tabs(["Login", "Create Account"])
    
    with tab1:
        with st.form("login_form"):
            user = st.text_input("Username")
            pwd = st.text_input("Password", type="password")
            if st.form_submit_button("Login"):
                if verify_admin(user, pwd):
                    st.session_state["admin_username"] = user
                    st.rerun()
                else:
                    st.error("Invalid username or password.")
                    
    with tab2:
        with st.form("register_form"):
            new_user = st.text_input("New Username")
            new_pwd = st.text_input("New Password", type="password")
            if st.form_submit_button("Create Account"):
                if new_user and new_pwd:
                    if register_admin(new_user, new_pwd):
                        st.success("Account created! Please switch to the Login tab.")
                    else:
                        st.error("Username already exists.")
                else:
                    st.error("Please fill in both fields.")
                    
    st.stop()
