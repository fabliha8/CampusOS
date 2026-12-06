import sqlite3
from pathlib import Path

# --------------------------------
# Database Configuration
# --------------------------------

BASE_DIR = Path(__file__).resolve().parent
DATABASE_DIR = BASE_DIR / "database"
DATABASE_PATH = DATABASE_DIR / "campusos.db"

TOTAL_BLOCKS = 200
BLOCKS_PER_CYLINDER = 10


# --------------------------------
# Database Connection
# --------------------------------

def get_db_connection():
    DATABASE_DIR.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    return conn



def _remove_retired_features_schema(conn):
    """Remove retired submission/workload features from older project databases.

    Older project copies may still contain submissions and an
    io_requests.submission_id foreign key. Rebuild io_requests without that
    column, preserve its useful disk-I/O rows, and remove retired tables.
    """
    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    io_columns = {row[1] for row in conn.execute("PRAGMA table_info(io_requests)")} if 'io_requests' in tables else set()
    if 'submission_id' not in io_columns and 'submissions' not in tables and 'workload_runs' not in tables:
        return

    conn.commit()
    conn.execute('PRAGMA foreign_keys = OFF')
    try:
        if 'io_requests' in tables and 'submission_id' in io_columns:
            conn.execute('DROP TABLE IF EXISTS io_requests_new')
            conn.execute("""
                CREATE TABLE io_requests_new (
                    request_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    file_id INTEGER,
                    block_number INTEGER NOT NULL,
                    cylinder INTEGER NOT NULL,
                    request_type TEXT NOT NULL CHECK(request_type IN ('read', 'write')),
                    status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending', 'serviced')),
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (file_id) REFERENCES files(file_id),
                    FOREIGN KEY (block_number) REFERENCES disk_blocks(block_number)
                )
            """)
            conn.execute("""
                INSERT INTO io_requests_new
                    (request_id,file_id,block_number,cylinder,request_type,status,created_at)
                SELECT request_id,file_id,block_number,cylinder,request_type,status,created_at
                FROM io_requests
            """)
            conn.execute('DROP TABLE io_requests')
            conn.execute('ALTER TABLE io_requests_new RENAME TO io_requests')
        conn.execute('DROP TABLE IF EXISTS submissions')
        conn.execute('DROP TABLE IF EXISTS workload_runs')
        conn.commit()
    finally:
        conn.execute('PRAGMA foreign_keys = ON')

# --------------------------------
# Create Database Tables
# --------------------------------

def init_db():

    conn = get_db_connection()

    try:
        conn.executescript("""

        -- Students Table
        CREATE TABLE IF NOT EXISTS students (
            student_id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_code TEXT NOT NULL UNIQUE,
            full_name TEXT NOT NULL,
            email TEXT UNIQUE,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );


        -- Courses Table
        CREATE TABLE IF NOT EXISTS courses (
            course_id INTEGER PRIMARY KEY AUTOINCREMENT,
            course_code TEXT NOT NULL UNIQUE,
            course_name TEXT NOT NULL
        );


        -- Student Course Enrollment
        CREATE TABLE IF NOT EXISTS enrollments (
            student_id INTEGER NOT NULL,
            course_id INTEGER NOT NULL,

            PRIMARY KEY (student_id, course_id),

            FOREIGN KEY (student_id)
                REFERENCES students(student_id)
                ON DELETE CASCADE,

            FOREIGN KEY (course_id)
                REFERENCES courses(course_id)
                ON DELETE CASCADE
        );


        -- Directories Table
        CREATE TABLE IF NOT EXISTS directories (
            directory_id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            course_id INTEGER,
            parent_directory_id INTEGER,
            directory_name TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (student_id)
                REFERENCES students(student_id),

            FOREIGN KEY (course_id)
                REFERENCES courses(course_id),

            FOREIGN KEY (parent_directory_id)
                REFERENCES directories(directory_id)
        );


        -- Files Table
        CREATE TABLE IF NOT EXISTS files (
            file_id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            course_id INTEGER,
            directory_id INTEGER,

            file_name TEXT NOT NULL,
            file_size_blocks INTEGER NOT NULL
                CHECK(file_size_blocks > 0),

            allocation_type TEXT NOT NULL
                CHECK(allocation_type IN (
                    'contiguous',
                    'linked',
                    'indexed'
                )),

            starting_block INTEGER,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (student_id)
                REFERENCES students(student_id),

            FOREIGN KEY (course_id)
                REFERENCES courses(course_id),

            FOREIGN KEY (directory_id)
                REFERENCES directories(directory_id)
        );


        -- Virtual Disk Blocks
        CREATE TABLE IF NOT EXISTS disk_blocks (
            block_number INTEGER PRIMARY KEY,

            file_id INTEGER,
            block_type TEXT NOT NULL DEFAULT 'free'
                CHECK(block_type IN ('free', 'data', 'index')),

            next_block INTEGER,

            FOREIGN KEY (file_id)
                REFERENCES files(file_id)
                ON DELETE SET NULL,

            FOREIGN KEY (next_block)
                REFERENCES disk_blocks(block_number)
        );

        
-- Indexed Allocation Entries
CREATE TABLE IF NOT EXISTS file_index_entries (
    entry_id INTEGER PRIMARY KEY AUTOINCREMENT,
    file_id INTEGER NOT NULL,
    index_block INTEGER NOT NULL,
    index_position INTEGER NOT NULL,
    data_block INTEGER NOT NULL,

    FOREIGN KEY (file_id)
        REFERENCES files(file_id)
        ON DELETE CASCADE,

    FOREIGN KEY (index_block)
        REFERENCES disk_blocks(block_number),

    FOREIGN KEY (data_block)
        REFERENCES disk_blocks(block_number),

    UNIQUE (file_id, index_position),
    UNIQUE (file_id, data_block)
);
        -- Disk I/O Requests (independent of any assignment-submission feature)
        CREATE TABLE IF NOT EXISTS io_requests (
            request_id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_id INTEGER,
            block_number INTEGER NOT NULL,
            cylinder INTEGER NOT NULL,
            request_type TEXT NOT NULL CHECK(request_type IN ('read', 'write')),
            status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending', 'serviced')),
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (file_id) REFERENCES files(file_id),
            FOREIGN KEY (block_number) REFERENCES disk_blocks(block_number)
        );


        -- Virtual Disk Configuration
        CREATE TABLE IF NOT EXISTS disk_config (
            config_id INTEGER PRIMARY KEY CHECK(config_id = 1),
            total_blocks INTEGER NOT NULL,
            blocks_per_cylinder INTEGER NOT NULL,
            initial_head INTEGER NOT NULL
        );


        -- Simulation History
        CREATE TABLE IF NOT EXISTS simulations (
            simulation_id INTEGER PRIMARY KEY AUTOINCREMENT,
            algorithm TEXT NOT NULL,
            initial_head INTEGER NOT NULL,
            request_queue TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );


        -- Simulation Results
        CREATE TABLE IF NOT EXISTS simulation_results (
            result_id INTEGER PRIMARY KEY AUTOINCREMENT,
            simulation_id INTEGER NOT NULL,

            service_order TEXT NOT NULL,
            total_head_movement INTEGER NOT NULL,
            average_head_movement REAL NOT NULL,

            FOREIGN KEY (simulation_id)
                REFERENCES simulations(simulation_id)
                ON DELETE CASCADE
        );

        """)

        # Insert disk configuration only once
        conn.execute("""
            INSERT OR IGNORE INTO disk_config
            (config_id, total_blocks, blocks_per_cylinder, initial_head)
            VALUES (1, ?, ?, 0)
        """, (TOTAL_BLOCKS, BLOCKS_PER_CYLINDER))

        # Create 200 virtual disk blocks
        conn.executemany("""
            INSERT OR IGNORE INTO disk_blocks
            (block_number, file_id, block_type, next_block)
            VALUES (?, NULL, 'free', NULL)
        """, [(i,) for i in range(TOTAL_BLOCKS)])

        conn.commit()
        _remove_retired_features_schema(conn)

        print("CampusOS database initialized successfully!")
        print(f"Database location: {DATABASE_PATH}")
        print(f"Total virtual blocks: {TOTAL_BLOCKS}")
        print(f"Blocks per cylinder: {BLOCKS_PER_CYLINDER}")

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


# --------------------------------
# Run Database Initialization
# --------------------------------

if __name__ == "__main__":
    init_db()
