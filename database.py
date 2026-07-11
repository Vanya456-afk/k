import sqlite3

def init_db():
    conn = sqlite3.connect('esports_tycoon.db')
    cursor = conn.cursor()
    
    # Таблица команд (профиль игрока)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS teams (
            user_id INTEGER PRIMARY KEY,
            team_name TEXT,
            money INTEGER DEFAULT 1000,
            fans INTEGER DEFAULT 0,
            bootcamp_level INTEGER DEFAULT 1,
            synergy INTEGER DEFAULT 50
        )
    ''')
    
    # Таблица киберспортсменов
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS players (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            owner_id INTEGER,
            nickname TEXT,
            role TEXT,
            skill INTEGER,
            morale INTEGER DEFAULT 100,
            salary INTEGER,
            FOREIGN KEY (owner_id) REFERENCES teams (user_id)
        )
    ''')
    
    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    print("База данных успешно инициализирована!")
