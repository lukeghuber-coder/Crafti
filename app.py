import streamlit as st
import datetime
import uuid
from db import get_schedule, get_scheduled_menu, place_order, clear_orders, get_orders_for_user, get_all_admins
from ui_components import render_header

st.set_page_config(page_title="Crew Ordering", page_icon="🍽️", layout="wide", initial_sidebar_state="collapsed")
render_header()

st.title("🍽️ Crew Ordering")

# Producer Routing Logic
producer_username = st.query_params.get("producer")

if not producer_username:
    st.info("👋 Welcome! Please enter your producer's name to load your specific catering options.")
    admins = get_all_admins()
    if not admins:
        st.warning("No producers have set up an account yet.")
        st.stop()
    
    with st.form("producer_search_form"):
        typed_admin = st.text_input("Enter your Producer's Name")
        submit_search = st.form_submit_button("Search")
        
        if submit_search and typed_admin:
            valid_admins = {a.lower(): a for a in admins}
            if typed_admin.strip().lower() in valid_admins:
                st.query_params["producer"] = valid_admins[typed_admin.strip().lower()]
                st.rerun()
            else:
                st.error("Producer not found. Please check the spelling and try again.")
    st.stop()

st.markdown(f"**Ordering for Producer:** {producer_username}")
st.markdown("Select a date and place your order.")

schedule = get_schedule(producer_username)
if not schedule:
    st.warning("No menus have been scheduled yet. Please check back later.")
    st.stop()

user_name = st.text_input("Your Full Name", placeholder="e.g., John Doe")

filtered_schedule = []
clean_user = user_name.strip().lower() if user_name else ""

for s in schedule:
    allowed = s.get('allowed_crew', '')
    if not allowed:
        filtered_schedule.append(s)
    elif clean_user:
        allowed_list = [n.strip().lower() for n in allowed.split(',')]
        if clean_user in allowed_list:
            filtered_schedule.append(s)

scheduled_dates = [item['date'] for item in filtered_schedule]

if not scheduled_dates:
    if user_name:
        st.info(f"Hi {user_name}, you do not have any shoot dates assigned to you.")
    else:
        st.info("Please enter your name to see your assigned dates.")
    st.stop()

if not user_name:
    st.info("Please enter your name above to view your schedule and place orders.")
    st.stop()

if 'current_date' not in st.session_state or st.session_state['current_date'] not in scheduled_dates:
    st.session_state['current_date'] = scheduled_dates[0]

selected_date_str = st.session_state['current_date']

if selected_date_str:

    menu = get_scheduled_menu(selected_date_str, producer_username)
    
    if menu:
        if menu.get("restaurant_url"):
            st.subheader(f"Menu for {selected_date_str}: [{menu['restaurant_name']}]({menu['restaurant_url']})")
        else:
            st.subheader(f"Menu for {selected_date_str}: {menu['restaurant_name']}")
        
        items = menu['parsed_items']
        
        categorized_items = {}
        for item in items:
            cat = item.get("Category", "Uncategorized")
            if cat not in categorized_items:
                categorized_items[cat] = []
            categorized_items[cat].append(item)
            
        if 'cart' not in st.session_state:
            st.session_state['cart'] = []
            
        st.markdown("""
            <style>
                /* Make Left Nav and Right Cart sticky */
                [data-testid="column"]:nth-of-type(1) > div:first-child,
                [data-testid="column"]:nth-of-type(3) > div:first-child {
                    position: -webkit-sticky;
                    position: sticky;
                    top: 3rem;
                    z-index: 100;
                }
                [data-testid="column"]:nth-of-type(3) [data-testid="stForm"] {
                    background-color: #0A2540;
                    border: none;
                    border-radius: 12px;
                    padding: 1.5rem;
                }
                [data-testid="column"]:nth-of-type(3) [data-testid="stForm"] p,
                [data-testid="column"]:nth-of-type(3) [data-testid="stForm"] h3,
                [data-testid="column"]:nth-of-type(3) [data-testid="stForm"] label,
                [data-testid="column"]:nth-of-type(3) [data-testid="stForm"] span {
                    color: white !important;
                }
                [data-testid="column"]:nth-of-type(3) [data-testid="stForm"] hr {
                    border-color: rgba(255,255,255,0.2);
                }
            </style>
        """, unsafe_allow_html=True)
        
        nav_col, main_col, cart_col = st.columns([1, 2.5, 1.5])
        
        with nav_col:
            st.markdown("### 📋 Categories")
            for cat in categorized_items.keys():
                anchor_name = cat.lower().replace(" ", "-")
                st.markdown(f"- [{cat}](#{anchor_name})")
        
        with main_col:
            idx = 0
            for cat, cat_items in categorized_items.items():
                anchor_name = cat.lower().replace(" ", "-")
                st.header(cat, anchor=anchor_name)
                
                cols = st.columns(3)
                
                for i, item in enumerate(cat_items):
                    name = item.get("Item", f"Item {idx+1}")
                    desc = item.get("Description", "")
                    price = item.get("Price", "")
                    has_options = len(item.get("Options", [])) > 0
                    
                    col = cols[i % 3]
                    with col.container(border=True):
                        st.markdown(f"**{name}**")
                        if price:
                            st.markdown(f"*{price}*")
                        if desc:
                            st.caption(desc)
                        
                        if st.button("Add to Order", key=f"btn_{idx}", use_container_width=True):
                            if len(st.session_state['cart']) < 3:
                                st.session_state['cart'].append({"id": str(uuid.uuid4()), "name": name, "item": item})
                                st.rerun()
                            else:
                                st.error("You can only select up to 3 items.")
                    idx += 1
                
                st.markdown("<br>", unsafe_allow_html=True)
                
        with cart_col:
            # Display Checklist FIRST
            st.markdown("### 📅 Your Schedule")
            with st.container(border=True):
                user_orders = get_orders_for_user(user_name, producer_username)
                ordered_dates = set(o['date'] for o in user_orders)
                for d in scheduled_dates:
                    btn_type = "primary" if selected_date_str == d else "secondary"
                    
                    if d in ordered_dates:
                        ucol1, ucol2 = st.columns([3, 1])
                        with ucol1:
                            if st.button(f"✅ {d}", key=f"sel_{d}", type=btn_type, use_container_width=True):
                                st.session_state['current_date'] = d
                                st.session_state['cart'] = []
                                st.rerun()
                        with ucol2:
                            if st.button("Undo", key=f"undo_{d}", help="Delete your order for this day"):
                                clear_orders(d, user_name, producer_username)
                                if selected_date_str == d:
                                    st.session_state['cart'] = []
                                st.rerun()
                    else:
                        if st.button(f"❌ {d} - Needs Order", key=f"sel_{d}", type=btn_type, use_container_width=True):
                            st.session_state['current_date'] = d
                            st.session_state['cart'] = []
                            st.rerun()

            st.markdown("<br>", unsafe_allow_html=True)
            
            if st.session_state['cart']:
                with st.form("order_form", border=False):
                    st.markdown("### 🛒 Your Order")
                    st.markdown("---")
                    
                    all_selections = []
                    
                    for i, cart_item in enumerate(st.session_state['cart']):
                        st.markdown(f"**Item {i+1}: {cart_item['name']}**")
                        
                        option_selections = {}
                        if "Options" in cart_item['item'] and cart_item['item']["Options"]:
                            for opt in cart_item['item']["Options"]:
                                opt_name = opt.get("OptionName", "Choice")
                                choices = opt.get("Choices", [])
                                if choices:
                                    key = f"opt_{cart_item['id']}_{opt_name}"
                                    option_selections[opt_name] = st.selectbox(opt_name, options=choices, key=key)
                        
                        customizations = st.text_input("Notes (Optional)", placeholder="e.g. No onions", key=f"note_{cart_item['id']}")
                        
                        all_selections.append({
                            "name": cart_item['name'],
                            "options": option_selections,
                            "notes": customizations
                        })
                        st.markdown("---")
                    
                    submit = st.form_submit_button("Place Order", type="primary", use_container_width=True)
                    clear = st.form_submit_button("Clear Cart", use_container_width=True)
                    
                    if clear:
                        st.session_state['cart'] = []
                        st.rerun()
                    
                    if submit:
                        if not user_name:
                            st.error("Please enter your name at the top of the page before ordering.")
                        else:
                            clear_orders(selected_date_str, user_name, producer_username)
                            for sel in all_selections:
                                final_cust = ""
                                if sel["options"]:
                                    opt_strings = [f"{k}: {v}" for k, v in sel["options"].items()]
                                    final_cust += " | ".join(opt_strings)
                                if sel["notes"]:
                                    if final_cust:
                                        final_cust += " || Notes: " + sel["notes"]
                                    else:
                                        final_cust = sel["notes"]
                                        
                                place_order(selected_date_str, producer_username, user_name, sel["name"], final_cust)
                                
                            st.success("Order placed successfully!")
                            st.session_state['cart'] = []
                            st.rerun()
            else:
                st.info("👈 Select up to 3 meals to build your order.")
