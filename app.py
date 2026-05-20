import streamlit as st
import mysql.connector
import pandas as pd
import plotly.express as px

# ---------------- DB CONNECTION ---------------- #
def get_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="Mysqlroot_19",
        database="logistic"
    )
    
    
# Creating a function to get a connection to the MySQL database using SQLAlchemy
conn = get_connection()
 
try:
    conn = get_connection()
except Exception as e:
    st.error(f"Database Connection Error: {e}")
    st.stop()


# Helper Function to Run Queries Easily
def run_query(query, params=None):
    return pd.read_sql(query, conn, params=params)


# Filter Reset Logic (Session State Callback)
def reset_filters():
    st.session_state["search_id_key"] = ""
    st.session_state["status_key"] = "All"
    st.session_state["origin_key"] = "All"
    st.session_state["dest_key"] = "All"
    st.session_state["courier_key"] = "All"
    st.session_state["start_date_key"] = pd.to_datetime("2025-01-01").date()
    st.session_state["end_date_key"] = pd.to_datetime("2025-12-31").date()


# ---------------- SIDE BAR ---------------- #

st.sidebar.header("🔍 Shipment Search & Filters")

search_id = st.sidebar.text_input("Search by Shipment ID", key="search_id_key")

status_options = ["All", "Delivered", "Cancelled", "In Transit"]
status_filter = st.sidebar.selectbox("Filter by Status", status_options, key="status_key")

# Dynamically pull list values for filters
db_origins = ["All"] + list(run_query("SELECT DISTINCT origin FROM shipments")['origin'].dropna())
origin_filter = st.sidebar.selectbox("Filter by Origin", db_origins, key="origin_key")

db_destinations = ["All"] + list(run_query("SELECT DISTINCT destination FROM shipments")['destination'].dropna())
dest_filter = st.sidebar.selectbox("Filter by Destination", db_destinations, key="dest_key")

db_couriers = ["All"] + list(run_query("SELECT DISTINCT name FROM courier_staff")['name'].dropna())
courier_filter = st.sidebar.selectbox("Filter by Courier", db_couriers, key="courier_key")

st.sidebar.subheader("📅 Date Range")
start_date = st.sidebar.date_input("Start Date", value=pd.to_datetime("2025-01-01"), key="start_date_key")
end_date = st.sidebar.date_input("End Date", value=pd.to_datetime("2025-12-31"), key="end_date_key")

# Clear Filters Button
st.sidebar.markdown("---")
st.sidebar.button("🧹 Clear All Filters", on_click=reset_filters, use_container_width=True)


# -----------------------------------------------------------------------------
# DATA ENGINE: Build Dynamic Main Query
# -----------------------------------------------------------------------------
main_query = """
    SELECT s.shipment_id, s.order_date, s.origin, s.destination, 
           s.weight, s.status, s.delivery_date, c.name AS courier_name,
           co.fuel_cost, co.labor_cost, co.misc_cost
    FROM shipments s
    LEFT JOIN courier_staff c ON s.courier_id = c.courier_id
    LEFT JOIN costs co ON s.shipment_id = co.shipment_id
    WHERE s.order_date BETWEEN %s AND %s
"""
query_params = [start_date, end_date]

if search_id.strip():
    main_query += " AND s.shipment_id = %s"
    query_params.append(search_id.strip())
if status_filter != "All":
    main_query += " AND s.status = %s"
    query_params.append(status_filter)
if origin_filter != "All":
    main_query += " AND s.origin = %s"
    query_params.append(origin_filter)
if dest_filter != "All":
    main_query += " AND s.destination = %s"
    query_params.append(dest_filter)
if courier_filter != "All":
    main_query += " AND c.name = %s"
    query_params.append(courier_filter)

# Execute main query
df = run_query(main_query, query_params)


# -----------------------------------------------------------------------------
# MAIN APP INTERFACE
# -----------------------------------------------------------------------------
st.title("📦 Logistics Command Center & Performance Dashboard")

# Create top-level navigation tabs
tab_kpis, tab_data, tab_analytics = st.tabs(["📊 Operational KPIs", "🔎 Filtered Shipments Data", "📈 Deep-Dive Analytical Views"])

# -----------------------------------------------------------------------------
# TAB 1: B. Operational KPIs
# -----------------------------------------------------------------------------
with tab_kpis:
    st.header("Operational Key Performance Indicators")
    total_shipments = len(df)
    
    if total_shipments > 0:
        delivered_pct = (len(df[df['status'] == 'Delivered']) / total_shipments) * 100
        cancelled_pct = (len(df[df['status'] == 'Cancelled']) / total_shipments) * 100
        
        # Delivery time calculations (in days)
        del_time_df = df[df['status'] == 'Delivered'].copy()
        if not del_time_df.empty:
            days_taken = (pd.to_datetime(del_time_df['delivery_date']) - pd.to_datetime(del_time_df['order_date'])).dt.days
            avg_delivery_time = days_taken.mean()
        else:
            avg_delivery_time = 0
            
        # Cost metrics 
        total_ops_cost = (df['fuel_cost'].fillna(0) + df['labor_cost'].fillna(0) + df['misc_cost'].fillna(0)).sum()
    else:
        delivered_pct = cancelled_pct = avg_delivery_time = total_ops_cost = 0

    # Display standard columns
    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("Total Shipments", f"{total_shipments:,}")
    col2.metric("Delivered Rate", f"{delivered_pct:.1f}%")
    col3.metric("Cancelled Rate", f"{cancelled_pct:.1f}%")
    col4.metric("Avg Delivery Time", f"{avg_delivery_time:.1f} Days" if avg_delivery_time > 0 else "N/A")
    col5.metric("Total Ops Cost", f"${total_ops_cost:,.2f}")

    st.markdown("---")
    st.subheader("Current Filter Status Summary")
    if total_shipments > 0:
        status_chart_df = df['status'].value_counts().reset_index()
        st.bar_chart(data=status_chart_df, x='status', y='count', color='#4A90E2')
    else:
        st.info("No records matching active filter choices.")


# -----------------------------------------------------------------------------
# TAB 2: A. Shipment Table
# -----------------------------------------------------------------------------
with tab_data:
    st.header("Filtered Shipment Dataset Records")
    if total_shipments > 0:
        st.dataframe(df, use_container_width=True)
    else:
        st.warning("No dataset results matched your filters.")


# -----------------------------------------------------------------------------
# TAB 3: C. Analytical Views
# -----------------------------------------------------------------------------
with tab_analytics:
    st.header("Analytical Insights Dashboard")
    
    # Nested tabs inside Analytics View
    view1, view2, view3, view4, view5 = st.tabs([
        "🚀 Delivery Performance", "🛵 Courier Performance", 
        "💰 Cost Analytics", "❌ Cancellation Analysis", "🏢 Warehouse Insights"
    ])

    # 1️⃣ Delivery Performance Insights
    with view1:
        st.subheader("Delivery Time & Route Analysis")
        
        # Calculate Average delivery time dynamically from database values mapped against routes
        delivery_perf_query = """
            SELECT CONCAT(s.origin, ' -> ', s.destination) as route,
                   AVG(DATEDIFF(s.delivery_date, s.order_date)) as actual_avg_days,
                   r.distance_km, r.avg_time_hours as expected_hours
            FROM shipments s
            JOIN routes r ON s.origin = r.origin AND s.destination = r.destination
            WHERE s.status = 'Delivered'
            GROUP BY s.origin, s.destination, r.distance_km, r.avg_time_hours
        """
        perf_df = run_query(delivery_perf_query)
        
        if not perf_df.empty:
            col_a, col_b = st.columns(2)
            with col_a:
                st.write("#### Average Delivery Time per Route (Days)")
                st.dataframe(perf_df[['route', 'actual_avg_days']], use_container_width=True)
                
            with col_b:
                st.write("#### Most Delayed Routes (Top 5)")
                delayed_routes = perf_df.sort_values(by='actual_avg_days', ascending=False).head(5)
                st.bar_chart(data=delayed_routes, x='route', y='actual_avg_days', color='#FF4B4B')
            
            st.markdown("---")
            st.write("#### Delivery Time vs Distance Comparison Scatterplot")
            fig_scatter = px.scatter(perf_df, x="distance_km", y="actual_avg_days", text="route",
                                     labels={"distance_km": "Distance (KM)", "actual_avg_days": "Avg Delivery Time (Days)"})
            st.plotly_chart(fig_scatter, use_container_width=True)
        else:
            st.info("No historical delivery performance data available to map.")

    # 2️⃣ Courier Performance
    with view2:
        st.subheader("Courier Operations Leaderboard")
        courier_query = """
            SELECT c.name as courier_name,
                   COUNT(s.shipment_id) as shipments_handled,
                   c.rating as avg_rating,
                   SUM(CASE WHEN s.status = 'Delivered' AND s.delivery_date <= s.order_date + INTERVAL 5 DAY THEN 1 ELSE 0 END) / COUNT(s.shipment_id) * 100 as on_time_delivery_pct
            FROM courier_staff c
            LEFT JOIN shipments s ON c.courier_id = s.courier_id
            GROUP BY c.courier_id, c.name, c.rating
        """
        courier_perf_df = run_query(courier_query)
        
        if not courier_perf_df.empty:
            st.dataframe(courier_perf_df, use_container_width=True)
            
            c_col1, c_col2 = st.columns(2)
            with c_col1:
                st.write("#### Shipments Handled per Courier")
                st.bar_chart(data=courier_perf_df, x='courier_name', y='shipments_handled', stack=True, color="#2183D3", width="stretch")
            with c_col2:
                st.write("#### Average Courier Rating Comparison")
                st.bar_chart(data=courier_perf_df, x='courier_name', y='avg_rating',stack = True, color='#F5A623', width="stretch")
        else:
            st.info("No courier records tracked.")

    # 3️⃣ Cost Analytics
    with view3:
        st.subheader("Granular Cost Breakdown Analysis")
        cost_query = """
            SELECT s.shipment_id, 
                   CONCAT(s.origin, ' -> ', s.destination) as route,
                   (co.fuel_cost + co.labor_cost + co.misc_cost) as total_cost,
                   co.fuel_cost, co.labor_cost, co.misc_cost
            FROM shipments s
            JOIN costs co ON s.shipment_id = co.shipment_id
        """
        cost_analysis_df = run_query(cost_query)
        
        if not cost_analysis_df.empty:
            st.write("#### ⚠️ High-Cost Shipments Alert (Top 5 Expensives)")
            high_cost_df = cost_analysis_df.sort_values(by='total_cost', ascending=False).head(5)
            st.dataframe(high_cost_df[['shipment_id', 'route', 'total_cost']], use_container_width=True)
            
            cost_col1, cost_col2 = st.columns(2)
            with cost_col1:
                st.write("#### Cost Structure Breakdown per Route")
                route_cost_df = cost_analysis_df.groupby('route')['total_cost'].mean().reset_index()
                st.bar_chart(data=route_cost_df, x='route', y='total_cost')
                
            with cost_col2:
                st.write("#### Global Financial Contribution Structure (Fuel vs Labor vs Misc)")
                total_fuel = cost_analysis_df['fuel_cost'].sum()
                total_labor = cost_analysis_df['labor_cost'].sum()
                total_misc = cost_analysis_df['misc_cost'].sum()
                
                pie_df = pd.DataFrame({
                    "Cost Component": ["Fuel Contribution", "Labor Contribution", "Misc / Handling Contribution"],
                    "Expended Value": [total_fuel, total_labor, total_misc]
                })
                fig_pie = px.pie(pie_df, values='Expended Value', names='Cost Component', hole=0.3)
                st.plotly_chart(fig_pie, use_container_width=True)
        else:
            st.info("No cost configuration details are recorded in the system database.")

    # 4️⃣ Cancellation Analysis
    with view4:
        st.subheader("System Interruption & Cancellation Metrics")
        
        cancel_origin_query = """
            SELECT origin, 
                   COUNT(CASE WHEN status = 'Cancelled' THEN 1 END) / COUNT(shipment_id) * 100 as cancellation_rate
            FROM shipments GROUP BY origin
        """
        cancel_courier_query = """
            SELECT c.name as courier_name, 
                   COUNT(CASE WHEN s.status = 'Cancelled' THEN 1 END) / COUNT(s.shipment_id) * 100 as cancellation_rate
            FROM shipments s
            JOIN courier_staff c ON s.courier_id = c.courier_id
            GROUP BY c.name
        """
        # Time-to-cancellation: evaluates tracking step duration for cancelled orders
        time_to_cancel_query = """
            SELECT s.shipment_id, 
                   DATEDIFF(MAX(t.timestamp), s.order_date) as days_until_cancelled
            FROM shipments s
            JOIN shipment_tracking t ON s.shipment_id = t.shipment_id
            WHERE s.status = 'Cancelled'
            GROUP BY s.shipment_id, s.order_date
        """
        
        can_df1 = run_query(cancel_origin_query)
        can_df2 = run_query(cancel_courier_query)
        can_df3 = run_query(time_to_cancel_query)
        
        col_c1, col_c2 = st.columns(2)
        with col_c1:
            st.write("#### Cancellation Rate by Origin Hub (%)")
            st.bar_chart(data=can_df1, x='origin', y='cancellation_rate', color='#D0021B')
        with col_c2:
            st.write("#### Cancellation Rate by Assigned Courier Staff (%)")
            st.bar_chart(data=can_df2, x='courier_name', y='cancellation_rate', color='#BD10E0')
            
        st.markdown("---")
        st.write("#### Time-to-Cancellation Distribution (Days from Order to Cancellation Event)")
        if not can_df3.empty:
            st.dataframe(can_df3, use_container_width=True)
        else:
            st.info("No tracked timeline metrics found for canceled shipments.")

    # 5️⃣ Warehouse Insights
    with view5:
        st.subheader("Warehouse Infrastructure Capacity Metrics")
        warehouse_query = """
            SELECT city, state, capacity 
            FROM warehouses 
            ORDER BY capacity DESC
        """
        # Join shipments with warehouses by city matching to find heavy routes traffic
        traffic_query = """
            SELECT w.city, COUNT(s.shipment_id) as shipment_traffic
            FROM warehouses w
            JOIN shipments s ON w.city = s.origin OR w.city = s.destination
            GROUP BY w.city
            ORDER BY shipment_traffic DESC
        """
        
        wh_df = run_query(warehouse_query)
        traffic_df = run_query(traffic_query)
        
        if not wh_df.empty:
            w_col1, w_col2 = st.columns(2)
            with w_col1:
                st.write("#### Warehouse Maximum Capacities")
                st.bar_chart(data=wh_df, x='city', y='capacity', color='#7ED321')
            with w_col2:
                st.write("#### High-Traffic Warehouse Cities (Volume Count)")
                st.bar_chart(data=traffic_df, x='city', y='shipment_traffic', color='#4A90E2')
        else:
            st.info("No localized regional tracking info found on file for active warehouses.")