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

# Database Schema Migration for Formation Column
def init_db():
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Nations (
            nation_id INTEGER PRIMARY KEY AUTOINCREMENT,
            nation_name TEXT UNIQUE NOT NULL
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Teams (
            team_id INTEGER PRIMARY KEY AUTOINCREMENT,
            team_name TEXT UNIQUE NOT NULL
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Players (
            player_id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            nation_id INTEGER,
            position TEXT,
            FOREIGN KEY (nation_id) REFERENCES Nations(nation_id)
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Stints (
            stint_id INTEGER PRIMARY KEY AUTOINCREMENT,
            player_id INTEGER,
            team_id INTEGER,
            max_ovr INTEGER,
            FOREIGN KEY (player_id) REFERENCES Players(player_id),
            FOREIGN KEY (team_id) REFERENCES Teams(team_id)
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS BestXIs (
            best_xi_id INTEGER PRIMARY KEY AUTOINCREMENT,
            xi_name TEXT NOT NULL,
            formation TEXT,
            slot_position TEXT NOT NULL,
            player_id INTEGER,
            formation_name TEXT DEFAULT 'Custom',
            FOREIGN KEY (player_id) REFERENCES Players(player_id)
        )
    """)
    
    # Auto-add formation_name column if missing from existing database schema
    cursor.execute("PRAGMA table_info(BestXIs)")
    columns = [column[1] for column in cursor.fetchall()]
    if "formation_name" not in columns:
        cursor.execute("ALTER TABLE BestXIs ADD COLUMN formation_name TEXT DEFAULT 'Custom'")
        
    conn.commit()
    conn.close()

init_db()

st.title("⚽ Football Hall of Fame Dashboard")

# Navigation Tabs
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "➕ Add Data", 
    "📊 View Hall of Fame", 
    "⭐ Best XI Builder", 
    "📋 Saved Best XIs",
    "✏️ Edit & Delete Data"
])

POSITION_GROUPS = {
    "GK": ["GK"],
    "CB": ["CB"],
    "LB": ["LB", "LWB"],
    "LWB": ["LWB", "LB"],
    "RB": ["RB", "RWB"],
    "RWB": ["RWB", "RB"],
    "LM": ["LM", "LW"],
    "LW": ["LW", "LM"],
    "RM": ["RM", "RW"],
    "RW": ["RW", "RM"],
    "ST": ["ST", "CF"],
    "CF": ["CF", "ST"],
    "CDM": ["CDM"],
    "CM": ["CM"],
    "CAM": ["CAM"]
}

ALL_POSITIONS = ["GK", "CB", "LB", "RB", "LWB", "RWB", "CDM", "CM", "CAM", "LM", "RM", "LW", "RW", "ST", "CF"]

def is_position_compatible(slot_pos, player_pos_str):
    if not player_pos_str or not slot_pos:
        return False
    player_positions = [p.strip() for p in player_pos_str.split(',')]
    allowed = POSITION_GROUPS.get(slot_pos, [slot_pos])
    return any(p in allowed for p in player_positions)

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
                selected_positions = st.multiselect("Positions (Select up to 3)", ALL_POSITIONS, max_selections=3)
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
                        st.success(f"Saved {player_name} ({pos_str})!")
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
        st.info("No players recorded yet.")

# -------------------------------------------------------------
# TAB 3: CUSTOM GRID BEST XI BUILDER
# -------------------------------------------------------------
with tab3:
    st.header("⭐ Custom Grid Best XI Builder")
    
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
            selected_club_filter = st.selectbox("Select Club:", teams_list)
            players_raw = players_raw[players_raw['team_name'] == selected_club_filter]
    elif xi_category == "Nation Best XI":
        nations_list = pd.read_sql_query("SELECT nation_name FROM Nations ORDER BY nation_name", conn)['nation_name'].tolist()
        if nations_list:
            selected_nation_filter = st.selectbox("Select Nation:", nations_list)
            players_raw = players_raw[players_raw['nation_name'] == selected_nation_filter]

    if players_raw.empty:
        st.warning("No players available for the selected criteria.")
    else:
        col_name, col_form = st.columns([2, 1])
        with col_name:
            default_title = f"Best XI - {selected_club_filter if selected_club_filter else selected_nation_filter if selected_nation_filter else 'All-Time'}"
            xi_name = st.text_input("Squad Title", value=default_title)
        with col_form:
            formation_input = st.text_input("Tactical Formation", value="4-3-3", placeholder="e.g. 4-3-3, 4-4-2, 3-5-2")

        st.caption("👇 Select a position for any grid box to assign a player to that slot on the pitch.")

        st.markdown("""
        <style>
        .custom-pitch-bg {
            background-color: #2e8b57;
            border: 4px solid #ffffff;
            border-radius: 10px;
            padding: 20px 10px;
            margin-bottom: 25px;
            box-shadow: inset 0 0 15px rgba(0,0,0,0.3);
        }
        .pitch-goal-top {
            border: 3px solid white;
            border-top: none;
            width: 140px;
            height: 35px;
            margin: -20px auto 10px auto;
        }
        .pitch-goal-bottom {
            border: 3px solid white;
            border-bottom: none;
            width: 140px;
            height: 35px;
            margin: 10px auto -20px auto;
        }
        .pitch-center-line {
            border-top: 3px solid rgba(255,255,255,0.8);
            margin: 20px 0;
            position: relative;
        }
        .pitch-center-circle {
            width: 60px;
            height: 60px;
            border: 3px solid rgba(255,255,255,0.8);
            border-radius: 50%;
            position: absolute;
            top: -31px;
            left: 50%;
            transform: translateX(-50%);
        }
        .view-player-badge {
            background: #0d1f14;
            border: 1.5px solid #2d6a4f;
            border-radius: 8px;
            padding: 8px 4px;
            text-align: center;
            color: #ffffff;
            margin: 4px 0;
            box-shadow: 0 4px 6px rgba(0,0,0,0.4);
        }
        .view-player-name {
            font-weight: 700;
            font-size: 13px;
            color: #ffffff;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }
        .view-player-meta {
            font-size: 11px;
            color: #a3b18a;
            font-weight: 600;
        }
        .view-player-flag {
            font-size: 10px;
            color: #dad7cd;
        }
        </style>
        """, unsafe_allow_html=True)

        squad_selection = {}
        used_player_ids = set()
        squad_ovrs = []

        st.markdown('<div class="custom-pitch-bg">', unsafe_allow_html=True)
        st.markdown('<div class="pitch-goal-top"></div>', unsafe_allow_html=True)

        grid_rows = 8
        cols_per_row = 5

        for r in range(1, grid_rows + 1):
            if r == 5:
                st.markdown('<div class="pitch-center-line"><div class="pitch-center-circle"></div></div>', unsafe_allow_html=True)

            cols = st.columns(cols_per_row)
            for c in range(1, cols_per_row + 1):
                box_id = f"R{r}C{c}"
                with cols[c - 1]:
                    pos_choice = st.selectbox(
                        f"Box {r}-{c}", 
                        ["-- None --"] + ALL_POSITIONS, 
                        key=f"pos_{box_id}",
                        label_visibility="collapsed"
                    )

                    if pos_choice != "-- None --":
                        eligible = players_raw[
                            players_raw['position'].apply(lambda p: is_position_compatible(pos_choice, p)) &
                            (~players_raw['player_id'].isin(used_player_ids))
                        ]
                        
                        p_map = {f"{row['full_name']} ({row['max_ovr']})": row['player_id'] for _, row in eligible.iterrows()}
                        p_options = ["-- Select Player --"] + list(p_map.keys())
                        
                        player_choice = st.selectbox(
                            f"Player {box_id}", 
                            p_options, 
                            key=f"p_{box_id}",
                            label_visibility="collapsed"
                        )

                        if player_choice != "-- Select Player --":
                            p_id = p_map[player_choice]
                            squad_selection[box_id] = {
                                "pos": pos_choice,
                                "player_id": p_id
                            }
                            used_player_ids.add(p_id)
                            p_ovr = int(players_raw[players_raw['player_id'] == p_id]['max_ovr'].values[0])
                            squad_ovrs.append(p_ovr)

        st.markdown('<div class="pitch-goal-bottom"></div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

        col_ovr, col_cap = st.columns(2)
        with col_ovr:
            avg_ovr = round(sum(squad_ovrs) / len(squad_ovrs), 1) if squad_ovrs else 0.0
            st.metric("⭐ Average Squad Rating", f"{avg_ovr} OVR" if avg_ovr > 0 else "N/A")

        if st.button("💾 Save Best XI Squad", type="primary"):
            if xi_name and squad_selection:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM BestXIs WHERE xi_name = ?", (xi_name.strip(),))
                
                f_name = formation_input.strip() if formation_input else "Custom"
                for box_id, s_data in squad_selection.items():
                    cursor.execute("""
                        INSERT INTO BestXIs (xi_name, formation, slot_position, player_id, formation_name)
                        VALUES (?, ?, ?, ?, ?)
                    """, (xi_name.strip(), box_id, s_data["pos"], s_data["player_id"], f_name))
                conn.commit()
                st.success(f"Saved squad '{xi_name}' ({f_name}) with {len(squad_selection)} players!")
            else:
                st.error("Select at least one position and player before saving.")

    conn.close()

# -------------------------------------------------------------
# TAB 4: VIEW & EDIT SAVED BEST XIs
# -------------------------------------------------------------
with tab4:
    st.header("📋 Saved Best XIs")
    conn = get_connection()
    xi_list_df = pd.read_sql_query("SELECT DISTINCT xi_name FROM BestXIs", conn)

    if not xi_list_df.empty:
        col_sel, col_edit, col_del = st.columns([3, 1, 1])
        with col_sel:
            chosen_xi = st.selectbox("🎯 Select Squad:", xi_list_df['xi_name'])
        
        detail_query = """
            SELECT 
                b.formation AS "box_id",
                b.slot_position AS "pos",
                b.player_id,
                b.formation_name,
                p.full_name AS "player_name",
                p.position AS "positions",
                n.nation_name AS "nation",
                s.max_ovr AS "max_ovr"
            FROM BestXIs b
            JOIN Players p ON b.player_id = p.player_id
            JOIN Nations n ON p.nation_id = n.nation_id
            LEFT JOIN Stints s ON p.player_id = s.player_id
            WHERE b.xi_name = ?
            GROUP BY b.formation
        """
        squad_df = pd.read_sql_query(detail_query, conn, params=(chosen_xi,))
        
        if not squad_df.empty:
            current_formation_name = squad_df["formation_name"].iloc[0] if "formation_name" in squad_df.columns and pd.notnull(squad_df["formation_name"].iloc[0]) else "Custom"
            
            if "editing_squad" not in st.session_state:
                st.session_state.editing_squad = False

            with col_edit:
                st.write(" ")
                st.write(" ")
                btn_label = "❌ Cancel Edit" if st.session_state.editing_squad else "✏️ Edit Squad"
                if st.button(btn_label):
                    st.session_state.editing_squad = not st.session_state.editing_squad
                    st.rerun()

            with col_del:
                st.write(" ")
                st.write(" ")
                if st.button("🗑️ Delete Squad", type="primary"):
                    conn.execute("DELETE FROM BestXIs WHERE xi_name = ?", (chosen_xi,))
                    conn.commit()
                    st.session_state.editing_squad = False
                    st.success(f"Deleted squad '{chosen_xi}'")
                    st.rerun()

            avg_rating = round(squad_df["max_ovr"].mean(), 1)
            st.markdown(f"### 🏟️ {chosen_xi} — `{current_formation_name}` (⭐ {avg_rating} OVR)")

            players_raw = pd.read_sql_query("""
                SELECT p.player_id, p.full_name, p.position, n.nation_name, t.team_name, MAX(s.max_ovr) as max_ovr
                FROM Players p
                JOIN Nations n ON p.nation_id = n.nation_id
                JOIN Stints s ON p.player_id = s.player_id
                JOIN Teams t ON s.team_id = t.team_id
                GROUP BY p.player_id
            """, conn)

            saved_matrix = {row['box_id']: row for _, row in squad_df.iterrows()}

            # EDIT MODE
            if st.session_state.editing_squad:
                st.info("✏️ **Edit Mode:** Update your formation name, grid position slots, or player choices below.")
                
                col_ename, col_eform = st.columns([2, 1])
                with col_ename:
                    updated_xi_name = st.text_input("Squad Title", value=chosen_xi, key=f"rename_{chosen_xi}")
                with col_eform:
                    updated_formation_name = st.text_input("Tactical Formation", value=current_formation_name, key=f"reform_{chosen_xi}")

                updated_squad = {}
                used_pids = set()

                st.markdown('<div class="custom-pitch-bg">', unsafe_allow_html=True)
                st.markdown('<div class="pitch-goal-top"></div>', unsafe_allow_html=True)

                grid_rows = 8
                cols_per_row = 5

                for r in range(1, grid_rows + 1):
                    if r == 5:
                        st.markdown('<div class="pitch-center-line"><div class="pitch-center-circle"></div></div>', unsafe_allow_html=True)

                    cols = st.columns(cols_per_row)
                    for c in range(1, cols_per_row + 1):
                        box_id = f"R{r}C{c}"
                        with cols[c - 1]:
                            default_pos = saved_matrix[box_id]['pos'] if box_id in saved_matrix else "-- None --"
                            default_pos_idx = (["-- None --"] + ALL_POSITIONS).index(default_pos) if default_pos in ALL_POSITIONS else 0

                            pos_choice = st.selectbox(
                                f"Edit Pos {box_id}", 
                                ["-- None --"] + ALL_POSITIONS, 
                                index=default_pos_idx,
                                key=f"edit_pos_{chosen_xi}_{box_id}",
                                label_visibility="collapsed"
                            )

                            if pos_choice != "-- None --":
                                eligible = players_raw[
                                    players_raw['position'].apply(lambda p: is_position_compatible(pos_choice, p)) &
                                    (~players_raw['player_id'].isin(used_pids))
                                ]
                                
                                p_map = {f"{row['full_name']} ({row['max_ovr']})": row['player_id'] for _, row in eligible.iterrows()}
                                p_options = ["-- Select Player --"] + list(p_map.keys())

                                default_p_idx = 0
                                if box_id in saved_matrix:
                                    existing_pid = saved_matrix[box_id]['player_id']
                                    for idx, (label, pid) in enumerate(p_map.items(), start=1):
                                        if pid == existing_pid:
                                            default_p_idx = idx
                                            break

                                player_choice = st.selectbox(
                                    f"Edit Player {box_id}", 
                                    p_options, 
                                    index=default_p_idx,
                                    key=f"edit_p_{chosen_xi}_{box_id}",
                                    label_visibility="collapsed"
                                )

                                if player_choice != "-- Select Player --":
                                    p_id = p_map[player_choice]
                                    updated_squad[box_id] = {
                                        "pos": pos_choice,
                                        "player_id": p_id
                                    }
                                    used_pids.add(p_id)

                st.markdown('<div class="pitch-goal-bottom"></div>', unsafe_allow_html=True)
                st.markdown('</div>', unsafe_allow_html=True)

                if st.button("💾 Save Updated Squad", type="primary"):
                    if updated_squad and updated_xi_name:
                        cursor = conn.cursor()
                        cursor.execute("DELETE FROM BestXIs WHERE xi_name = ?", (chosen_xi,))
                        f_fmt = updated_formation_name.strip() if updated_formation_name else "Custom"
                        for box_id, s_data in updated_squad.items():
                            cursor.execute("""
                                INSERT INTO BestXIs (xi_name, formation, slot_position, player_id, formation_name)
                                VALUES (?, ?, ?, ?, ?)
                            """, (updated_xi_name.strip(), box_id, s_data["pos"], s_data["player_id"], f_fmt))
                        conn.commit()
                        st.session_state.editing_squad = False
                        st.success(f"Successfully updated '{updated_xi_name}' ({f_fmt})!")
                        st.rerun()
                    else:
                        st.error("Select at least one position and player before saving.")

            # DISPLAY MODE
            else:
                st.markdown('<div class="custom-pitch-bg">', unsafe_allow_html=True)
                st.markdown('<div class="pitch-goal-top"></div>', unsafe_allow_html=True)

                grid_rows = 8
                cols_per_row = 5

                for r in range(1, grid_rows + 1):
                    if r == 5:
                        st.markdown('<div class="pitch-center-line"><div class="pitch-center-circle"></div></div>', unsafe_allow_html=True)

                    cols = st.columns(cols_per_row)
                    for c in range(1, cols_per_row + 1):
                        box_id = f"R{r}C{c}"
                        with cols[c - 1]:
                            if box_id in saved_matrix:
                                p_info = saved_matrix[box_id]
                                st.markdown(f"""
                                <div class="view-player-badge">
                                    <div class="view-player-name">{p_info['player_name']}</div>
                                    <div class="view-player-meta">📍 {p_info['pos']} | ⭐ {p_info['max_ovr']}</div>
                                    <div class="view-player-flag">🏳️ {p_info['nation']}</div>
                                </div>
                                """, unsafe_allow_html=True)

                st.markdown('<div class="pitch-goal-bottom"></div>', unsafe_allow_html=True)
                st.markdown('</div>', unsafe_allow_html=True)

                st.subheader("📋 Squad Roster Table")
                display_table = squad_df[["pos", "player_name", "positions", "nation", "max_ovr"]].rename(columns={
                    "pos": "Position Slot",
                    "player_name": "Player Name",
                    "positions": "Eligible Positions",
                    "nation": "Nation",
                    "max_ovr": "Peak OVR"
                })
                st.dataframe(display_table, use_container_width=True, hide_index=True)
    else:
        st.info("No saved squads yet.")

    conn.close()

# -------------------------------------------------------------
# TAB 5: EDIT, DELETE & BACKUP DATA
# -------------------------------------------------------------
with tab5:
    st.header("✏️ Edit, Delete & Backup Data")
    sub_tab1, sub_tab2, sub_tab3 = st.tabs(["✏️ Edit Data", "🗑️ Delete Data", "💾 Backup Database"])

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

                curr_positions = [pos.strip() for pos in str(p_data['position']).split(",") if pos.strip() in ALL_POSITIONS]
                updated_positions = st.multiselect("Positions (Select up to 3)", ALL_POSITIONS, default=curr_positions, max_selections=3)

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
                        cursor.execute("UPDATE Players SET full_name = ?, nation_id = ?, position = ? WHERE player_id = ?",
                                       (updated_name.strip(), new_nat_id, pos_str, int(p_data['player_id'])))
                        cursor.execute("UPDATE Stints SET team_id = ?, max_ovr = ? WHERE player_id = ?",
                                       (new_tm_id, updated_ovr, int(p_data['player_id'])))
                        conn.commit()
                        st.success(f"Updated {updated_name}!")
                        st.rerun()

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
            st.subheader("Delete Team")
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
        db_path = "fifa_hof.db"
        if os.path.exists(db_path):
            with open(db_path, "rb") as fp:
                st.download_button("📥 Download fifa_hof.db", data=fp, file_name="fifa_hof.db", mime="application/x-sqlite3", type="primary")