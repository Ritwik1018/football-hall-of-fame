import sqlite3

def create_database():
    conn = sqlite3.connect('fifa_hof.db')
    cursor = conn.cursor()

    cursor.execute("PRAGMA foreign_keys = ON;")

    # 1. Nations
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS Nations (
            nation_id INTEGER PRIMARY KEY AUTOINCREMENT,
            nation_name TEXT UNIQUE NOT NULL
        )
    ''')

    # 2. Teams
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS Teams (
            team_id INTEGER PRIMARY KEY AUTOINCREMENT,
            team_name TEXT UNIQUE NOT NULL
        )
    ''')

    # 3. Players (position now stores multi-position strings like "CAM, CM, LW")
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS Players (
            player_id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            nation_id INTEGER,
            position TEXT NOT NULL,
            FOREIGN KEY (nation_id) REFERENCES Nations(nation_id)
        )
    ''')

    # 4. Stints
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS Stints (
            stint_id INTEGER PRIMARY KEY AUTOINCREMENT,
            player_id INTEGER,
            team_id INTEGER,
            max_ovr INTEGER NOT NULL,
            seasons_played TEXT,
            FOREIGN KEY (player_id) REFERENCES Players(player_id),
            FOREIGN KEY (team_id) REFERENCES Teams(team_id)
        )
    ''')

    # 5. Best XIs Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS BestXIs (
            xi_id INTEGER PRIMARY KEY AUTOINCREMENT,
            xi_name TEXT NOT NULL,
            formation TEXT NOT NULL,
            slot_position TEXT NOT NULL,
            player_id INTEGER,
            FOREIGN KEY (player_id) REFERENCES Players(player_id)
        )
    ''')

    conn.commit()
    conn.close()
    print("Database updated for multi-position support!")

if __name__ == "__main__":
    create_database()