import streamlit as st
import pandas as pd
from db import get_schedule, get_orders_for_date
from ui_components import render_header, require_admin_login

st.set_page_config(page_title="Producer Master List", page_icon="📋", layout="wide", initial_sidebar_state="collapsed")
render_header()
producer_username = require_admin_login()

st.title("📋 Producer Master List")
st.markdown("Consolidated view of all orders for a specific date.")

schedule = get_schedule(producer_username)
if not schedule:
    st.warning("No menus have been scheduled yet.")
    st.stop()

scheduled_dates = [item['date'] for item in schedule]

selected_date_str = st.selectbox("Select Date to View Orders", options=scheduled_dates)

if selected_date_str:
    orders = get_orders_for_date(selected_date_str, producer_username)
    
    if not orders:
        st.info(f"No orders placed yet for {selected_date_str}.")
    else:
        # Group orders by item
        grouped_orders = {}
        for order in orders:
            item = order['item_name']
            if item not in grouped_orders:
                grouped_orders[item] = []
            grouped_orders[item].append(order)
            
        st.subheader(f"Order Summary for {selected_date_str}")
        
        for item, item_orders in grouped_orders.items():
            st.markdown(f"### {len(item_orders)}x {item}")
            for order in item_orders:
                custom = f" (*{order['customizations']}*)" if order['customizations'] else ""
                st.markdown(f"- {order['user_name']}{custom}")

        st.divider()
        st.subheader("Raw Order Data")
        df = pd.DataFrame(orders)
        # Reorder columns for display
        df = df[['user_name', 'item_name', 'customizations']]
        st.dataframe(df, use_container_width=True)
