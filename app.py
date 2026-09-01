# ==============================================================================
# ⚽ FOOTBALL HALL OF FAME DASHBOARD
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

# Position compatibility helper
POSITION_GROUPS = {
    "GK": ["GK"],
    "CB": ["CB"],
    "LB": ["LB", "LWB"],
    "RB": ["RB", "RWB"],
    "LWB": ["LWB", "LB"],
    "RWB": ["RWB", "RB"],
    "CDM": ["CDM", "CM"],
    "CM": ["CM", "CDM", "CAM"],
    "CAM": ["CAM", "CM"],
    "LM": ["LM", "LW"],
    "RM": ["RM", "RW"],
    "LW": ["LW", "LM"],
    "RW": ["RW", "RM"],
    "ST": ["ST", "CF"],
    "CF": ["CF", "ST"]
}

def is_position_compatible(slot_pos, player_pos_str):
    if not player_pos_str:
        return False
    player_positions = [p.strip() for p in player_pos_str.split(',')]
    allowed_positions = POSITION_GROUPS.get(slot_pos, [slot_pos])
    return any(p in allowed_positions for p in player_positions)

def detect_formation_name(selected_slots):
    defenders = sum(1 for slot in selected_slots if slot in ["CB1", "CB2", "CB3", "LB", "RB", "LWB", "RWB"])
    midfielders = sum(1 for slot in selected_slots if slot in ["CDM1", "CDM2", "CM1", "CM2", "CAM", "LM", "RM"])
    forwards = sum(1 for slot in selected_slots if slot in ["LW", "RW", "ST1", "ST2", "CF"])
    
    base = f"{defenders}-{midfielders}-{forwards}"
    if "CAM" in selected_slots and "CDM1" in selected_slots:
        return f"{base} (Attacking)"
    elif "CDM1" in selected_slots and "CDM2" in selected_slots:
        return f"{base} (Holding)"
    return base

# -------------------------------------------------------------
# TAB 1: ADD DATA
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
# TAB 2: VIEW HALL OF FAME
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
    st.header("⭐ Best XI Tactical Builder")
    
    xi_category = st.radio("Select XI Type:", ["Club Best XI", "Nation Best XI", "All-Time Best XI"], horizontal=True)
    
    conn = get_connection()
    
    players_raw = pd.read_sql_query("""
        SELECT p.player_id, p.full_name, p.position, n.nation_name, t.team_name, MAX(s.max_ovr) as max_ovr
        FROM Players p
        JOIN Nations n ON p.nation_id = n.nation_id
        JOIN Stints s ON p.player_id = s.player_id
        JOIN Teams t ON s.team_id = t.team_id
        GROUP BY p.player_id
    """, conn)

    selected_club_filter = None
    selected_nation_filter = None

    if xi_category == "Club Best XI":
        teams_list = pd.read_sql_query("SELECT team_name FROM Teams ORDER BY team_name", conn)['team_name'].tolist()
        if teams_list:
            selected_club_filter = st.selectbox("Select Club for this XI:", teams_list)
            players_raw = players_raw[players_raw['team_name'] == selected_club_filter]
    elif xi_category == "Nation Best XI":
        nations_list = pd.read_sql_query("SELECT nation_name FROM Nations ORDER BY nation_name", conn)['nation_name'].tolist()
        if nations_list:
            selected_nation_filter = st.selectbox("Select Nation for this XI:", nations_list)
            players_raw = players_raw[players_raw['nation_name'] == selected_nation_filter]

    if players_raw.empty:
        st.warning("No players available for the selected criteria.")
    else:
        col_title, col_form = st.columns([2, 1])
        with col_title:
            default_title = f"Best XI - {selected_club_filter if selected_club_filter else selected_nation_filter if selected_nation_filter else 'All-Time'}"
            xi_name = st.text_input("Squad Title", value=default_title)
        
        with col_form:
            preset_formation = st.selectbox("Tactical Preset", ["4-3-3", "4-2-3-1", "4-4-2", "3-5-2"])

        if preset_formation == "4-3-3":
            slots_config = {"GK": "GK", "LB": "LB", "CB1": "CB", "CB2": "CB", "RB": "RB", "CM1": "CM", "CM2": "CM", "CAM": "CAM", "LW": "LW", "ST1": "ST", "RW": "RW"}
        elif preset_formation == "4-2-3-1":
            slots_config = {"GK": "GK", "LB": "LB", "CB1": "CB", "CB2": "CB", "RB": "RB", "CDM1": "CDM", "CDM2": "CDM", "CAM": "CAM", "LM": "LM", "RM": "RM", "ST1": "ST"}
        elif preset_formation == "4-4-2":
            slots_config = {"GK": "GK", "LB": "LB", "CB1": "CB", "CB2": "CB", "RB": "RB", "LM": "LM", "CM1": "CM", "CM2": "CM", "RM": "RM", "ST1": "ST", "ST2": "ST"}
        else: # 3-5-2
            slots_config = {"GK": "GK", "CB1": "CB", "CB2": "CB", "CB3": "CB", "CDM1": "CDM", "CDM2": "CDM", "LM": "LM", "CAM": "CAM", "RM": "RM", "ST1": "ST", "ST2": "ST"}

        auto_formation_name = detect_formation_name(list(slots_config.keys()))
        st.caption(f"🛡️ **Detected Tactical System:** {auto_formation_name}")

        squad_selection = {}
        selected_player_ids = set()
        player_ovrs = []

        # PITCH UI STYLING & BOARD
        st.markdown("""
        <style>
        .pitch-zone {
            background: rgba(27, 67, 50, 0.25);
            border-radius: 8px;
            padding: 8px 12px;
            margin-bottom: 12px;
            border-left: 4px solid #2d6a4f;
        }
        </style>
        """, unsafe_allow_html=True)

        st.markdown("### 🏟️ Tactical Pitch Board")
        
        attack_slots = {k: v for k, v in slots_config.items() if v in ["LW", "RW", "ST", "CF"]}
        mid_slots = {k: v for k, v in slots_config.items() if v in ["CM", "CAM", "CDM", "LM", "RM"]}
        def_slots = {k: v for k, v in slots_config.items() if v in ["CB", "LB", "RB", "LWB", "RWB"]}
        gk_slots = {k: v for k, v in slots_config.items() if v == "GK"}

        def render_slot_row(zone_name, slots_dict, icon):
            st.markdown(f"<div class='pitch-zone'><b>{icon} {zone_name}</b></div>", unsafe_allow_html=True)
            cols = st.columns(max(len(slots_dict), 1))
            for idx, (slot_key, target_pos) in enumerate(slots_dict.items()):
                with cols[idx]:
                    eligible_df = players_raw[players_raw['position'].apply(lambda p: is_position_compatible(target_pos, p))]
                    eligible_df = eligible_df[~eligible_df['player_id'].isin(selected_player_ids)]

                    options_map = {f"{row['full_name']} ({row['position']} - OVR {row['max_ovr']})": row['player_id'] for _, row in eligible_df.iterrows()}
                    options_list = ["-- Select Player --"] + list(options_map.keys())

                    choice = st.selectbox(f"📍 {slot_key} ({target_pos})", options_list, key=f"pitch_{slot_key}")
                    if choice != "-- Select Player --":
                        p_id = options_map[choice]
                        squad_selection[slot_key] = p_id
                        selected_player_ids.add(p_id)
                        p_ovr = int(players_raw[players_raw['player_id'] == p_id]['max_ovr'].values[0])
                        player_ovrs.append(p_ovr)

        render_slot_row("Attackers", attack_slots, "⚡")
        render_slot_row("Midfielders", mid_slots, "⚙️")
        render_slot_row("Defenders", def_slots, "🛡️")
        render_slot_row("Goalkeeper", gk_slots, "🧤")

        st.divider()
        col_ovr, col_cap = st.columns(2)
        
        with col_ovr:
            avg_ovr = round(sum(player_ovrs) / len(player_ovrs), 1) if player_ovrs else 0.0
            st.metric("⭐ Average Squad Rating", f"{avg_ovr} OVR" if avg_ovr > 0 else "N/A")

        with col_cap:
            chosen_player_names = [players_raw[players_raw['player_id'] == pid]['full_name'].values[0] for pid in squad_selection.values()]
            captain_name = st.selectbox("👑 Assign Squad Captain", ["-- Select Captain --"] + chosen_player_names)

        if st.button("💾 Save Best XI Squad", type="primary"):
            if xi_name and len(squad_selection) > 0:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM BestXIs WHERE xi_name = ?", (xi_name.strip(),))
                
                for slot, pid in squad_selection.items():
                    cursor.execute("""
                        INSERT INTO BestXIs (xi_name, formation, slot_position, player_id)
                        VALUES (?, ?, ?, ?)
                    """, (xi_name.strip(), auto_formation_name, slot, pid))
                conn.commit()
                st.success(f"Saved Best XI: '{xi_name}' ({auto_formation_name})!")
            else:
                st.error("Please enter a squad name and select at least one player.")

    conn.close()

# -------------------------------------------------------------
# TAB 4: VIEW SAVED BEST XIs
# -------------------------------------------------------------
with tab4:
    st.header("📋 Saved Best XIs")
    conn = get_connection()
    xi_list_df = pd.read_sql_query("SELECT DISTINCT xi_name FROM BestXIs", conn)

    if not xi_list_df.empty:
        col_sel, col_del = st.columns([3, 1])
        with col_sel:
            chosen_xi = st.selectbox("🎯 Select Squad to View:", xi_list_df['xi_name'])
        
        detail_query = """
            SELECT 
                b.slot_position AS "Slot",
                b.formation AS "Formation",
                p.full_name AS "Player Name",
                p.position AS "Positions",
                n.nation_name AS "Nation",
                s.max_ovr AS "Peak OVR"
            FROM BestXIs b
            JOIN Players p ON b.player_id = p.player_id
            JOIN Nations n ON p.nation_id = n.nation_id
            LEFT JOIN Stints s ON p.player_id = s.player_id
            WHERE b.xi_name = ?
            GROUP BY b.slot_position
        """
        squad_df = pd.read_sql_query(detail_query, conn, params=(chosen_xi,))
        
        if not squad_df.empty:
            formation_used = squad_df["Formation"].iloc[0] if "Formation" in squad_df.columns else "Custom"
            avg_rating = round(squad_df["Peak OVR"].mean(), 1)
            
            st.markdown(f"### 🏟️ {chosen_xi}")
            st.caption(f"⚙️ **System:** {formation_used} | ⭐ **Team Rating:** {avg_rating} OVR")
            
            st.markdown("""
            <style>
            .pitch-card {
                background: linear-gradient(135deg, #1b4332 0%, #081c15 100%);
                border: 2px solid #52b788;
                border-radius: 10px;
                padding: 10px;
                text-align: center;
                margin-bottom: 10px;
                color: white;
            }
            .player-title { font-weight: bold; font-size: 14px; color: #d8f3dc; }
            .player-sub { font-size: 11px; color: #b7e4c7; }
            </style>
            """, unsafe_allow_html=True)

            attack_df = squad_df[squad_df['Slot'].str.contains('ST|CF|LW|RW', regex=True)]
            mid_df = squad_df[squad_df['Slot'].str.contains('CM|CAM|CDM|LM|RM', regex=True)]
            def_df = squad_df[squad_df['Slot'].str.contains('CB|LB|RB|LWB|RWB', regex=True)]
            gk_df = squad_df[squad_df['Slot'].str.contains('GK', regex=True)]

            def render_pitch_row(zone_title, row_df):
                if not row_df.empty:
                    st.markdown(f"**{zone_title}**")
                    cols = st.columns(len(row_df))
                    for idx, (_, row) in enumerate(row_df.iterrows()):
                        with cols[idx]:
                            st.markdown(f"""
                            <div class="pitch-card">
                                <div class="player-title">{row['Player Name']}</div>
                                <div class="player-sub">📍 {row['Slot']} | 🌟 {row['Peak OVR']} OVR</div>
                                <div class="player-sub">🏳️ {row['Nation']}</div>
                            </div>
                            """, unsafe_allow_html=True)

            render_pitch_row("⚡ Forwards", attack_df)
            render_pitch_row("⚙️ Midfielders", mid_df)
            render_pitch_row("🛡️ Defenders", def_df)
            render_pitch_row("🧤 Goalkeeper", gk_df)

            st.divider()

            with st.expander("📊 View Detailed Squad Table"):
                st.table(squad_df[["Slot", "Player Name", "Positions", "Nation", "Peak OVR"]])

        with col_del:
            st.write(" ")
            st.write(" ")
            if st.button("🗑️ Delete Squad", type="primary"):
                conn.execute("DELETE FROM BestXIs WHERE xi_name = ?", (chosen_xi,))
                conn.commit()
                st.success(f"Deleted squad '{chosen_xi}'")
                st.rerun()
    else:
        st.info("No Best XI squads saved yet. Build one in Tab 3!")

    conn.close()

# -------------------------------------------------------------
# TAB 5: EDIT, DELETE & BACKUP DATA
# -------------------------------------------------------------
with tab5:
    st.header("✏️ Edit, Delete & Backup Data")
    
    sub_tab1, sub_tab2, sub_tab3 = st.tabs(["✏️ Edit Data", "🗑️ Delete Data", "💾 Backup Database"])
    all_positions = ["GK", "CB", "LB", "RB", "LWB", "RWB", "CDM", "CM", "CAM", "LM", "RM", "LW", "RW", "ST", "CF"]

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

        conn.close()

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

        conn.close()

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