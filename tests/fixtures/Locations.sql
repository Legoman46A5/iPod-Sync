CREATE TABLE location (item_pid INTEGER NOT NULL, sub_id INTEGER NOT NULL DEFAULT 0, base_location_id INTEGER DEFAULT 0, location TEXT, date_created INTEGER DEFAULT 0, file_size INTEGER, PRIMARY KEY (item_pid, sub_id));
CREATE TABLE base_location (id INTEGER PRIMARY KEY, path TEXT);
