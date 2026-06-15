"""
Case management component
"""
import streamlit as st
from datetime import datetime
from typing import List, Dict

from frontend.utils.api_client import api_client


def render_case_manager():
    """Render case management interface"""
    st.header("📁 Case Management")
    
    tab1, tab2, tab3 = st.tabs(["Create Case", "View Cases", "Case Details"])
    
    with tab1:
        _render_create_case()
    
    with tab2:
        _render_case_list()
    
    with tab3:
        _render_case_details()


def _render_create_case():
    """Render case creation form"""
    st.subheader("Create New Investigation Case")
    
    with st.form("create_case_form"):
        col1, col2 = st.columns(2)
        
        with col1:
            case_number = st.text_input(
                "FIR Number *",
                placeholder="KER/2024/XXXXX",
                help="Enter the official FIR number"
            )
            title = st.text_input(
                "Case Title *",
                placeholder="Brief description of the case"
            )
        
        with col2:
            crime_type = st.selectbox(
                "Crime Type",
                ["Financial Fraud", "Phishing", "Identity Theft", 
                 "Cyberbullying", "Ransomware", "Data Breach", "Other"]
            )
            priority = st.slider("Priority", 1, 5, 3)
        
        description = st.text_area(
            "Case Description",
            placeholder="Detailed description of the incident..."
        )
        
        assigned_officer = st.text_input(
            "Assigned Officer",
            placeholder="Officer name/badge number"
        )
        
        submitted = st.form_submit_button("Create Case", use_container_width=True)
        
        if submitted:
            if not case_number or not title:
                st.error("FIR Number and Title are required!")
                return
            
            case_data = {
                "case_number": case_number,
                "title": title,
                "description": description,
                "crime_type": crime_type,
                "priority": priority,
                "assigned_officer": assigned_officer or "Unassigned",
                "status": "open"
            }
            
            result = api_client.post("/api/v1/cases/", case_data)
            
            if "error" not in result:
                st.success(f"Case {case_number} created successfully! You can now proceed to other modules.")
                # Immediately make the new case the active one for all modules
                st.session_state.current_case = result
                st.session_state.selected_case = result
                st.session_state.investigation_case = result
                st.session_state.evidence_case = result
                st.session_state.network_case = result
                
                # Optional: Switch to the details tab to show the user the new case
                # This requires finding the tab index, which is more complex.
                # For now, just setting the state is enough.
            else:
                st.error(f"Failed to create case: {result.get('detail', 'Unknown error')}")


def _render_case_list():
    """Render list of cases"""
    st.subheader("Active Cases")
    
    # Filters
    col1, col2, col3 = st.columns(3)
    with col1:
        status_filter = st.selectbox(
            "Status",
            ["All", "open", "closed", "pending"]
        )
    with col2:
        crime_filter = st.selectbox(
            "Crime Type",
            ["All", "Financial Fraud", "Phishing", "Identity Theft", 
             "Cyberbullying", "Ransomware"]
        )
    
    # Fetch cases
    params = {}
    if status_filter != "All":
        params["status"] = status_filter
    if crime_filter != "All":
        params["crime_type"] = crime_filter
    
    result = api_client.get("/api/v1/cases/", params)
    
    if "error" in result:
        st.error("Failed to load cases")
        return
    
    cases = result.get("cases", [])
    
    if not cases:
        st.info("No cases found")
        return
    
    # Display as table
    import pandas as pd
    
    df = pd.DataFrame([
        {
            "Case #": c["case_number"],
            "Title": c["title"],
            "Type": c["crime_type"],
            "Status": c["status"],
            "Priority": "🔴" * c["priority"] + "⚪" * (5 - c["priority"]),
            "Officer": c["assigned_officer"],
            "Created": c["created_at"][:10] if c["created_at"] else ""
        }
        for c in cases
    ])
    
    st.dataframe(df, use_container_width=True, hide_index=True)
    
    # Selection
    case_numbers = [c["case_number"] for c in cases]
    selected = st.selectbox("Select case to view details", ["-- Select --"] + case_numbers)
    
    if selected != "-- Select --":
        selected_case = next(c for c in cases if c["case_number"] == selected)
        st.session_state.selected_case = selected_case


def _render_case_details():
    """Render detailed case view"""
    if "selected_case" not in st.session_state or not st.session_state.selected_case:
        st.info("Select a case from the list above to view details")
        return
    
    case = st.session_state.selected_case
    
    st.subheader(f"Case: {case['case_number']}")
    
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Status", case["status"].upper())
    with col2:
        st.metric("Priority", "🔴" * case["priority"])
    with col3:
        st.metric("Assigned", case["assigned_officer"])
    
    st.markdown("### Description")
    st.write(case["description"] or "No description provided")
    
    # Actions
    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("Start OSINT Investigation", use_container_width=True):
            st.session_state.investigation_case = case
            st.session_state.current_page = "OSINT Investigation"
            st.rerun()
    with col2:
        if st.button("View Network", use_container_width=True):
            st.session_state.network_case = case
            st.session_state.current_page = "Network Analysis"
            st.rerun()
    with col3:
        if st.button("Upload Evidence", use_container_width=True):
            st.session_state.evidence_case = case
            st.session_state.current_page = "Document Intelligence"
            st.rerun()