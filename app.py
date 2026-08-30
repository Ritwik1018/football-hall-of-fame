# ==============================================================================
# ⚽ FOOTBALL HALL OF FAME - USER MANUAL & CHEAT SHEET
# ==============================================================================
#
# 🚀 1. HOW TO RUN THE APP LOCALLY:
#    - Open VS Code in your 'HallOfFame' folder.
#    - Open the terminal (Ctrl + ~).
#    - Type: streamlit run app.py
#    - Press Enter. The app will launch in your browser at http://localhost:8501
#
# 💾 2. HOW SAVING WORKS (AUTOMATIC!):
#    - Every time you click an "Add", "Save", or "Submit" button in the web UI,
#      the app instantly writes and saves (commits) the data into 'fifa_hof.db'.
#    - You DO NOT need to press Ctrl+S to save player data. SQLite saves it live!
#    - (If you edit this app.py code file in VS Code, press Ctrl+S to save the code changes).
#
# 🛑 3. HOW TO SAFELY STOP AND CLOSE THE LOCAL APP:
#    - Step 1: Close the browser tab.
#    - Step 2: Go to your VS Code terminal and press 'Ctrl + C' on your keyboard.
#              This shuts down the local Streamlit server and safely closes all database connections.
#
# ==============================================================================

import sqlite3
import pandas as pd
import streamlit as st
import os

st.set_page_config(page_title="Football Hall of Fame", layout="wide")

def get_connection():
    conn = sqlite3.connect('fifa_hof.db')
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

st.title("⚽ Football Hall of Fame Dashboard")

# Navigation Tabs
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "➕ Add Data", 
    "📊 View Hall of Fame", 
    "⭐ Best XI Builder", 
    "📋 Saved Best XIs",
    "✏️ Edit & Delete Data"
])

# -------------------------------------------------------------
# TAB 1: ADD DATA (Nations, Teams, Players, Peak Rating)
# -------------------------------------------------------------
with tab1:
    st.header("Add New Entries")
    col1, col2 = st.columns(2)

    conn = get_connection()

    with col1:
        st.subheader("1. Add Nation / Team")
        with st.form("add_nation_form", clear_on_submit=True):
            new_nation = st.text_input("Nation Name")
            if st.form_submit_button("Add Nation"):
                if new_nation:
                    try:
                        conn.execute("INSERT INTO Nations (nation_name) VALUES (?)", (new_nation.strip(),))
                        conn.commit()
                        st.success(f"Added Nation: {new_nation}")
                    except Exception:
                        st.error("Nation already exists or error occurred.")

        with st.form("add_team_form", clear_on_submit=True):
            new_team = st.text_input("Team Name")
            if st.form_submit_button("Add Team"):
                if new_team:
                    try:
                        conn.execute("INSERT INTO Teams (team_name) VALUES (?)", (new_team.strip(),))
                        conn.commit()
                        st.success(f"Added Team: {new_team}")
                    except Exception:
                        st.error("Team already exists or error occurred.")

    with col2:
        st.subheader("2. Add Player Details")
        nations_df = pd.read_sql_query("SELECT * FROM Nations ORDER BY nation_name", conn)
        teams_df = pd.read_sql_query("SELECT * FROM Teams ORDER BY team_name", conn)

        if nations_df.empty or teams_df.empty:
            st.warning("Please add at least one Nation and one Team first.")
        else:
            with st.form("add_player_form", clear_on_submit=True):
                player_name = st.text_input("Player Full Name")
                selected_nation = st.selectbox("Nation", nations_df['nation_name'])
                
                # Multi-select up to 3 positions
                all_positions = ["GK", "CB", "LB", "RB", "LWB", "RWB", "CDM", "CM", "CAM", "LM", "RM", "LW", "RW", "ST", "CF"]
                selected_positions = st.multiselect("Positions (Select up to 3)", all_positions, max_selections=3)
                
                selected_team = st.selectbox("Club Managed At", teams_df['team_name'])
                max_ovr = st.number_input("Peak Overall (OVR)", min_value=40, max_value=99, value=85)

                if st.form_submit_button("Save Player"):
                    if player_name and selected_positions:
                        pos_str = ", ".join(selected_positions)
                        nat_id = int(nations_df[nations_df['nation_name'] == selected_nation]['nation_id'].values[0])
                        tm_id = int(teams_df[teams_df['team_name'] == selected_team]['team_id'].values[0])

                        cursor = conn.cursor()
                        cursor.execute("INSERT INTO Players (full_name, nation_id, position) VALUES (?, ?, ?)", 
                                       (player_name.strip(), nat_id, pos_str))
                        player_id = cursor.lastrowid

                        cursor.execute("INSERT INTO Stints (player_id, team_id, max_ovr) VALUES (?, ?, ?)",
                                       (player_id, tm_id, max_ovr))
                        conn.commit()
                        st.success(f"Saved {player_name} ({pos_str}) to Hall of Fame!")
                    elif not selected_positions:
                        st.error("Please select at least one position.")

    conn.close()

# -------------------------------------------------------------
# TAB 2: VIEW HALL OF FAME (Auto-categorized & Hidden Serial Numbers)
# -------------------------------------------------------------
with tab2:
    st.header("Hall of Fame Archive")
    conn = get_connection()
    
    query = '''
        SELECT 
            p.full_name AS "Player Name",
            n.nation_name AS "Nation",
            p.position AS "Positions",
            t.team_name AS "Team",
            s.max_ovr AS "Peak OVR"
        FROM Stints s
        JOIN Players p ON s.player_id = p.player_id
        JOIN Nations n ON p.nation_id = n.nation_id
        JOIN Teams t ON s.team_id = t.team_id
    '''
    df = pd.read_sql_query(query, conn)
    conn.close()

    if not df.empty:
        view_mode = st.radio("Group By:", ["By Team", "By Nation", "All Players"], horizontal=True)

        if view_mode == "By Team":
            selected_t = st.selectbox("Select Team", df["Team"].unique())
            st.dataframe(df[df["Team"] == selected_t], use_container_width=True, hide_index=True)
        elif view_mode == "By Nation":
            selected_n = st.selectbox("Select Nation", df["Nation"].unique())
            st.dataframe(df[df["Nation"] == selected_n], use_container_width=True, hide_index=True)
        else:
            st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("No players recorded yet. Add some in the first tab!")

# -------------------------------------------------------------
# TAB 3: BEST XI BUILDER
# -------------------------------------------------------------
with tab3:
    st.header("Build a Best XI Squad")
    conn = get_connection()
    players_df = pd.read_sql_query("""
        SELECT p.player_id, p.full_name || ' (' || p.position || ' - OVR ' || MAX(s.max_ovr) || ')' AS display_name
        FROM Players p
        JOIN Stints s ON p.player_id = s.player_id
        GROUP BY p.player_id
    """, conn)

    if players_df.empty:
        st.warning("Add players to your database before building a Best XI.")
    else:
        xi_name = st.text_input("Best XI Title (e.g., 'All-Time Liverpool XI' or 'Ultimate France XI')")
        formation = st.selectbox("Formation", ["4-3-3", "4-2-3-1", "4-4-2", "3-5-2"])

        slots = ["GK", "LB", "CB1", "CB2", "RB", "CM1", "CM2", "CAM", "LW", "ST", "RW"]

        st.subheader("Select Starters")
        squad_selection = {}
        player_options = dict(zip(players_df['display_name'], players_df['player_id']))
        options_list = ["-- None --"] + list(player_options.keys())

        cols = st.columns(3)
        for i, slot in enumerate(slots):
            with cols[i % 3]:
                selected_p = st.selectbox(f"Position: {slot}", options_list, key=f"slot_{slot}")
                if selected_p != "-- None --":
                    squad_selection[slot] = player_options[selected_p]

        if st.button("Save Best XI Squad"):
            if xi_name and len(squad_selection) > 0:
                cursor = conn.cursor()
                for slot, pid in squad_selection.items():
                    cursor.execute("""
                        INSERT INTO BestXIs (xi_name, formation, slot_position, player_id)
                        VALUES (?, ?, ?, ?)
                    """, (xi_name, formation, slot, pid))
                conn.commit()
                st.success(f"Saved Best XI: '{xi_name}'!")
            else:
                st.error("Please provide a name and assign at least one player.")

    conn.close()

# -------------------------------------------------------------
# TAB 4: VIEW SAVED BEST XIs
# -------------------------------------------------------------
with tab4:
    st.header("Saved Best XIs")
    conn = get_connection()
    xi_list_df = pd.read_sql_query("SELECT DISTINCT xi_name FROM BestXIs", conn)

    if not xi_list_df.empty:
        chosen_xi = st.selectbox("Select Squad", xi_list_df['xi_name'])
        
        detail_query = """
            SELECT 
                b.slot_position AS "Position Slot",
                p.full_name AS "Player Name",
                p.position AS "Eligible Positions",
                n.nation_name AS "Nation"
            FROM BestXIs b
            JOIN Players p ON b.player_id = p.player_id
            JOIN Nations n ON p.nation_id = n.nation_id
            WHERE b.xi_name = ?
        """
        squad_df = pd.read_sql_query(detail_query, conn, params=(chosen_xi,))
        st.subheader(f"Squad: {chosen_xi}")
        st.table(squad_df)
    else:
        st.info("No Best XI squads saved yet.")

    conn.close()

# -------------------------------------------------------------
# TAB 5: EDIT, DELETE & BACKUP DATA
# -------------------------------------------------------------
with tab5:
    st.header("✏️ Edit, Delete & Backup Data")
    
    sub_tab1, sub_tab2, sub_tab3 = st.tabs(["✏️ Edit Data", "🗑️ Delete Data", "💾 Backup Database"])
    
    all_positions = ["GK", "CB", "LB", "RB", "LWB", "RWB", "CDM", "CM", "CAM", "LM", "RM", "LW", "RW", "ST", "CF"]

    # --- SUB-TAB 1: EDIT DATA ---
    with sub_tab1:
        st.subheader("Edit Player Details")
        conn = get_connection()
        
        players_query = """
            SELECT p.player_id, p.full_name, p.nation_id, p.position, s.team_id, s.max_ovr, n.nation_name, t.team_name
            FROM Players p
            LEFT JOIN Stints s ON p.player_id = s.player_id
            LEFT JOIN Nations n ON p.nation_id = n.nation_id
            LEFT JOIN Teams t ON s.team_id = t.team_id
        """
        players_df = pd.read_sql_query(players_query, conn)
        nations_df = pd.read_sql_query("SELECT * FROM Nations ORDER BY nation_name", conn)
        teams_df = pd.read_sql_query("SELECT * FROM Teams ORDER BY team_name", conn)

        if not players_df.empty:
            players_df['display_label'] = players_df['full_name'] + " (" + players_df['team_name'].fillna('No Team') + ")"
            selected_player_label = st.selectbox("Select Player to Edit", players_df['display_label'])

            p_data = players_df[players_df['display_label'] == selected_player_label].iloc[0]

            with st.form("edit_player_form"):
                updated_name = st.text_input("Player Name", value=p_data['full_name'])
                
                nat_list = nations_df['nation_name'].tolist()
                default_nat_idx = nat_list.index(p_data['nation_name']) if p_data['nation_name'] in nat_list else 0
                updated_nation = st.selectbox("Nation", nat_list, index=default_nat_idx)

                curr_positions = [pos.strip() for pos in str(p_data['position']).split(",") if pos.strip() in all_positions]
                updated_positions = st.multiselect("Positions (Select up to 3)", all_positions, default=curr_positions, max_selections=3)

                team_list = teams_df['team_name'].tolist()
                default_team_idx = team_list.index(p_data['team_name']) if p_data['team_name'] in team_list else 0
                updated_team = st.selectbox("Club Managed At", team_list, index=default_team_idx)

                curr_ovr = int(p_data['max_ovr']) if pd.notnull(p_data['max_ovr']) else 85
                updated_ovr = st.number_input("Peak Overall (OVR)", min_value=40, max_value=99, value=curr_ovr)

                if st.form_submit_button("Update Player Information"):
                    if updated_name and updated_positions:
                        pos_str = ", ".join(updated_positions)
                        new_nat_id = int(nations_df[nations_df['nation_name'] == updated_nation]['nation_id'].values[0])
                        new_tm_id = int(teams_df[teams_df['team_name'] == updated_team]['team_id'].values[0])

                        cursor = conn.cursor()
                        cursor.execute("""
                            UPDATE Players 
                            SET full_name = ?, nation_id = ?, position = ? 
                            WHERE player_id = ?
                        """, (updated_name.strip(), new_nat_id, pos_str, int(p_data['player_id'])))

                        cursor.execute("""
                            UPDATE Stints 
                            SET team_id = ?, max_ovr = ? 
                            WHERE player_id = ?
                        """, (new_tm_id, updated_ovr, int(p_data['player_id'])))

                        conn.commit()
                        st.success(f"Updated {updated_name}'s details successfully!")
                        st.rerun()
                    elif not updated_positions:
                        st.error("Please select at least one position.")
        else:
            st.info("No players available to edit.")

        st.divider()

        col_t, col_n = st.columns(2)
        with col_t:
            st.subheader("Edit Team Name")
            if not teams_df.empty:
                team_to_edit = st.selectbox("Select Team to Rename", teams_df['team_name'], key="edit_t_select")
                new_team_name = st.text_input("New Team Name", value=team_to_edit)
                if st.button("Update Team Name"):
                    if new_team_name and new_team_name != team_to_edit:
                        cursor = conn.cursor()
                        cursor.execute("UPDATE Teams SET team_name = ? WHERE team_name = ?", (new_team_name.strip(), team_to_edit))
                        conn.commit()
                        st.success(f"Renamed Team to '{new_team_name}'!")
                        st.rerun()

        with col_n:
            st.subheader("Edit Nation Name")
            if not nations_df.empty:
                nation_to_edit = st.selectbox("Select Nation to Rename", nations_df['nation_name'], key="edit_n_select")
                new_nation_name = st.text_input("New Nation Name", value=nation_to_edit)
                if st.button("Update Nation Name"):
                    if new_nation_name and new_nation_name != nation_to_edit:
                        cursor = conn.cursor()
                        cursor.execute("UPDATE Nations SET nation_name = ? WHERE nation_name = ?", (new_nation_name.strip(), nation_to_edit))
                        conn.commit()
                        st.success(f"Renamed Nation to '{new_nation_name}'!")
                        st.rerun()

        conn.close()

    # --- SUB-TAB 2: DELETE DATA ---
    with sub_tab2:
        col1, col2 = st.columns(2)
        conn = get_connection()

        with col1:
            st.subheader("Delete a Player")
            del_players_df = pd.read_sql_query("""
                SELECT p.player_id, p.full_name || ' (' || t.team_name || ')' AS label
                FROM Players p
                LEFT JOIN Stints s ON p.player_id = s.player_id
                LEFT JOIN Teams t ON s.team_id = t.team_id
            """, conn)

            if not del_players_df.empty:
                player_to_del = st.selectbox("Select Player to Delete", del_players_df['label'])
                if st.button("❌ Delete Player", type="primary"):
                    target_id = int(del_players_df[del_players_df['label'] == player_to_del]['player_id'].values[0])
                    cursor = conn.cursor()
                    cursor.execute("DELETE FROM BestXIs WHERE player_id = ?", (target_id,))
                    cursor.execute("DELETE FROM Stints WHERE player_id = ?", (target_id,))
                    cursor.execute("DELETE FROM Players WHERE player_id = ?", (target_id,))
                    conn.commit()
                    st.success(f"Deleted {player_to_del}!")
                    st.rerun()
            else:
                st.info("No players to delete.")

        with col2:
            st.subheader("Delete Team or Nation")
            
            del_teams_df = pd.read_sql_query("SELECT * FROM Teams ORDER BY team_name", conn)
            if not del_teams_df.empty:
                team_to_del = st.selectbox("Select Team to Delete", del_teams_df['team_name'])
                if st.button("❌ Delete Team"):
                    target_t_id = int(del_teams_df[del_teams_df['team_name'] == team_to_del]['team_id'].values[0])
                    cursor = conn.cursor()
                    cursor.execute("DELETE FROM Stints WHERE team_id = ?", (target_t_id,))
                    cursor.execute("DELETE FROM Teams WHERE team_id = ?", (target_t_id,))
                    conn.commit()
                    st.success(f"Deleted Team: {team_to_del}!")
                    st.rerun()

            st.divider()

            del_nations_df = pd.read_sql_query("SELECT * FROM Nations ORDER BY nation_name", conn)
            if not del_nations_df.empty:
                nation_to_del = st.selectbox("Select Nation to Delete", del_nations_df['nation_name'])
                if st.button("❌ Delete Nation"):
                    target_n_id = int(del_nations_df[del_nations_df['nation_name'] == nation_to_del]['nation_id'].values[0])
                    cursor = conn.cursor()
                    cursor.execute("DELETE FROM Nations WHERE nation_id = ?", (target_n_id,))
                    conn.commit()
                    st.success(f"Deleted Nation: {nation_to_del}!")
                    st.rerun()

        conn.close()

    # --- SUB-TAB 3: BACKUP DATABASE ---
    with sub_tab3:
        st.subheader("💾 Download Database Backup")
        st.write("Click below to download the latest copy of your database (`fifa_hof.db`) to your phone or PC.")
        
        db_path = "fifa_hof.db"
        if os.path.exists(db_path):
            with open(db_path, "rb") as fp:
                st.download_button(
                    label="📥 Download fifa_hof.db",
                    data=fp,
                    file_name="fifa_hof.db",
                    mime="application/x-sqlite3",
                    type="primary"
                )
        else:
            st.error("Database file not found.")