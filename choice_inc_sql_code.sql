-- Authentication table 

CREATE TABLE IF NOT EXISTS users (
    username  TEXT PRIMARY KEY,    -- needs to be 1-20 characters and validated as such
    pin_hash  TEXT NOT NULL        -- outputs a 64-char SHA-256 hex digest
);


--  Save data table

CREATE TABLE IF NOT EXISTS saves (
    username   TEXT PRIMARY KEY,    
    save_data  TEXT NOT NULL,       
    saved_at   TEXT NOT NULL,       
    FOREIGN KEY (username) REFERENCES users(username) ON DELETE CASCADE
);


