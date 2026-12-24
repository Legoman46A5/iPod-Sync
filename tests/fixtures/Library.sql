CREATE TABLE ml_database_status (key TEXT, value TEXT, PRIMARY KEY(key));
CREATE TABLE genre_map (id INTEGER NOT NULL, genre TEXT NOT NULL, genre_order INTEGER DEFAULT 0, genre_order_section INTEGER, genre_blank INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (id), UNIQUE (genre));
CREATE TABLE store_info (item_pid INTEGER NOT NULL, store_kind INTEGER, date_purchased INTEGER DEFAULT 0, date_released INTEGER DEFAULT 0, account_id INTEGER, key_versions INTEGER, key_platform_id INTEGER, key_id INTEGER, store_item_id INTEGER, store_link_id INTEGER, composer_id INTEGER, artist_id INTEGER, playlist_id INTEGER, storefront_id INTEGER, genre_id INTEGER, relevance REAL, popularity REAL, PRIMARY KEY (item_pid));
CREATE TABLE video_info (item_pid INTEGER PRIMARY KEY, has_alternate_audio INTEGER, has_subtitles INTEGER, has_closed_captions INTEGER, season_number INTEGER, audio_track_id INTEGER, subtitle_track_id INTEGER, series_name TEXT, sort_series_name TEXT, episode_id TEXT, episode_sort_id INTEGER, network_name TEXT, extended_content_rating TEXT, movie_info TEXT);
CREATE TABLE item (pid INTEGER NOT NULL, revision_level INTEGER, media_kind INTEGER DEFAULT 0, is_itunes_u INTEGER DEFAULT 0, is_song INTEGER DEFAULT 0, is_audio_book INTEGER DEFAULT 0, is_music_video INTEGER DEFAULT 0, is_movie INTEGER DEFAULT 0, is_tv_show INTEGER DEFAULT 0, is_ringtone INTEGER DEFAULT 0, is_voice_memo INTEGER DEFAULT 0, is_rental INTEGER DEFAULT 0, is_podcast INTEGER DEFAULT 0, date_modified INTEGER DEFAULT 0, date_backed_up INTEGER DEFAULT 0, year INTEGER DEFAULT 0, content_rating INTEGER DEFAULT 0, content_rating_level INTEGER DEFAULT 0, is_compilation INTEGER, is_user_disabled INTEGER DEFAULT 0, remember_bookmark INTEGER DEFAULT 0, exclude_from_shuffle INTEGER DEFAULT 0, artwork_status INTEGER, artwork_cache_id INTEGER DEFAULT 0, start_time_ms REAL DEFAULT 0, stop_time_ms REAL DEFAULT 0, total_time_ms REAL DEFAULT 0, total_burn_time_ms REAL, track_number INTEGER DEFAULT 0, track_count INTEGER DEFAULT 0, disc_number INTEGER DEFAULT 0, disc_count INTEGER DEFAULT 0, bpm INTEGER DEFAULT 0, relative_volume INTEGER, eq_preset TEXT, radio_stream_status TEXT, genius_id INTEGER DEFAULT 0, genre_id INTEGER DEFAULT 0, category_id INTEGER DEFAULT 0, album_pid INTEGER DEFAULT 0, artist_pid INTEGER DEFAULT 0, composer_pid INTEGER DEFAULT 0, title TEXT, artist TEXT, album TEXT, album_artist TEXT, composer TEXT, sort_title TEXT, sort_artist TEXT, sort_album TEXT, sort_album_artist TEXT, sort_composer TEXT, title_order INTEGER, artist_order INTEGER, album_order INTEGER, genre_order INTEGER, composer_order INTEGER, album_artist_order INTEGER, album_by_artist_order INTEGER, series_name_order INTEGER, comment TEXT, grouping TEXT, description TEXT, description_long TEXT, copyright TEXT, in_songs_collection INTEGER NOT NULL DEFAULT 0, title_blank INTEGER NOT NULL DEFAULT 0, artist_blank INTEGER NOT NULL DEFAULT 0, album_artist_blank INTEGER NOT NULL DEFAULT 0, album_blank INTEGER NOT NULL DEFAULT 0, composer_blank INTEGER NOT NULL DEFAULT 0, grouping_blank INTEGER NOT NULL DEFAULT 0, title_order_section BLOB, artist_order_section BLOB, album_order_section BLOB, album_artist_order_section BLOB, composer_order_section BLOB, genre_order_section BLOB, series_name_order_section BLOB, is_audible_audio_book NOT NULL DEFAULT 0, album_artist_pid INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (pid));
CREATE TABLE album (pid INTEGER NOT NULL, kind INTEGER, artwork_status INTEGER, artwork_item_pid INTEGER, artist_pid INTEGER, user_rating INTEGER, name TEXT, name_order INTEGER, all_compilations INTEGER, feed_url TEXT, season_number INTEGER, sort_name TEXT, name_order_section INTEGER, artist TEXT NOT NULL DEFAULT '', sort_artist TEXT, artist_order_section INTEGER, name_blank INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (pid));
CREATE TABLE item_artist (pid INTEGER NOT NULL, kind INTEGER, artwork_status INTEGER, artwork_album_pid INTEGER, name TEXT, name_order INTEGER, sort_name TEXT, name_order_section INTEGER, name_blank INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (pid));
CREATE TABLE album_artist (pid INTEGER NOT NULL, kind INTEGER, artwork_status INTEGER, artwork_album_pid INTEGER, name TEXT, name_order INTEGER, sort_name TEXT, name_order_section INTEGER, name_blank INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (pid));
CREATE TABLE composer (pid INTEGER NOT NULL, name TEXT, name_order INTEGER, sort_name TEXT, name_order_section INTEGER, name_blank INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (pid));
CREATE TABLE avformat_info (item_pid INTEGER NOT NULL, sub_id INTEGER NOT NULL DEFAULT 0, audio_format INTEGER, duration INTEGER, gapless_heuristic_info INTEGER, gapless_encoding_delay INTEGER, gapless_encoding_drain INTEGER, gapless_last_frame_resynch INTEGER, volume_normalization_energy INTEGER, PRIMARY KEY (item_pid, sub_id));
CREATE TABLE container (pid INTEGER PRIMARY KEY, distinguished_kind INTEGER, name TEXT, name_order INTEGER, description TEXT, parent_pid INTEGER, media_kinds INTEGER, date_modified INTEGER DEFAULT 0, is_hidden INTEGER, workout_template_id INTEGER, smart_is_folder INTEGER, smart_is_dynamic INTEGER, smart_is_filtered INTEGER, smart_is_genius INTEGER, smart_enabled_only INTEGER, smart_is_limited INTEGER, smart_limit_kind INTEGER, smart_limit_order INTEGER, smart_limit_value INTEGER, smart_reverse_limit_order INTEGER, smart_criteria BLOB, date_created INTEGER DEFAULT 0);
CREATE TABLE item_to_container (item_pid INTEGER, container_pid INTEGER, physical_order INTEGER, shuffle_order INTEGER);
CREATE TABLE podcast_info (item_pid INTEGER PRIMARY KEY, external_guid TEXT, feed_url TEXT, feed_keywords TEXT, date_released INTEGER DEFAULT 0);
CREATE TABLE container_seed (ROWID INTEGER PRIMARY KEY, container_pid INTEGER NOT NULL, item_pid INTEGER NOT NULL, seed_order INTEGER DEFAULT 0, UNIQUE (container_pid, item_pid));
CREATE TABLE db_info (pid INTEGER PRIMARY KEY, primary_container_pid INTEGER, media_folder_url TEXT, audio_language INTEGER, subtitle_language INTEGER, bib BLOB, rib BLOB);
CREATE TABLE store_link (id INTEGER PRIMARY KEY, url TEXT);
CREATE TABLE _SqliteDatabaseProperties (key TEXT, value TEXT, UNIQUE(key));
CREATE TRIGGER update_item_in_songs_collection AFTER UPDATE OF media_kind, is_rental ON item BEGIN UPDATE item SET in_songs_collection = ((item.media_kind&1) AND ((item.media_kind&2)=0 AND item.is_rental=0)) WHERE item.pid = new.pid; END;
CREATE TRIGGER update_item_title_blank AFTER UPDATE OF title ON item BEGIN UPDATE item SET title_blank = (title = '' OR title IS NULL) WHERE item.pid = new.pid; END;
CREATE TRIGGER update_item_artist_blank AFTER UPDATE OF item_artist ON item BEGIN UPDATE item SET artist_blank = (artist = '' OR artist IS NULL) WHERE item.pid = new.pid; END;
CREATE TRIGGER update_item_album_artist_blank AFTER UPDATE OF album_artist ON item BEGIN UPDATE item SET album_artist_blank = (album_artist = '' OR album_artist IS NULL) WHERE item.pid = new.pid; END;
CREATE TRIGGER update_item_album_blank AFTER UPDATE OF album ON item BEGIN UPDATE item SET album_blank = (album = '' OR album IS NULL) WHERE item.pid = new.pid; END;
CREATE TRIGGER update_item_composer_blank AFTER UPDATE OF composer ON item BEGIN UPDATE item SET composer_blank = (composer = '' OR composer IS NULL) WHERE item.pid = new.pid; END;
CREATE TRIGGER trigger_avformat_info_insert AFTER INSERT ON avformat_info
BEGIN
UPDATE item SET
  is_audible_audio_book = IFNULL((new.audio_format BETWEEN 401 AND 406) AND (new.sub_id = 0), 0)
WHERE item.pid = new.item_pid;
UPDATE item SET
  media_kind = CASE (is_audible_audio_book=1) WHEN 1 THEN 8 ELSE media_kind END
WHERE item.pid = new.item_pid;
END;
CREATE TRIGGER update_item_grouping_blank AFTER UPDATE OF grouping ON item BEGIN UPDATE item SET grouping_blank = (grouping = '' OR grouping IS NULL) WHERE item.pid = new.pid; END;
CREATE TRIGGER update_is_kind_of_field AFTER UPDATE OF is_song, is_audio_book, is_music_video, is_movie, is_tv_show, is_ringtone, is_podcast, is_rental ON item BEGIN
INSERT OR REPLACE INTO ext_item_view_membership(item_pid, movie_mbr, movie_rental_mbr) VALUES(new.pid, (new.is_movie AND (NOT new.is_rental) AND (NOT new.is_podcast)), (new.is_movie AND new.is_rental));
END;
CREATE TRIGGER update_item_sort_title AFTER UPDATE OF sort_title ON item BEGIN
		UPDATE item SET
			title_order_section = iPhoneSortSection(iPhoneSortKey(sort_title))
			WHERE item.pid = NEW.pid;
END;
CREATE TRIGGER update_item_media_kind AFTER UPDATE OF media_kind ON item BEGIN
UPDATE item SET is_song=((new.media_kind&1)!=0), is_audio_book=((new.media_kind&8)!=0), is_music_video=((new.media_kind&32)!=0), is_movie=((new.media_kind&2)!=0), is_tv_show=((new.media_kind&64)!=0), is_ringtone=((new.media_kind&16384)!=0), is_podcast=((new.media_kind&4)!=0), is_rental=((new.media_kind&32768)!=0) WHERE pid = new.pid;
END;
CREATE TABLE ext_item_view_membership (item_pid INTEGER PRIMARY KEY, movie_mbr INTEGER, movie_rental_mbr INTEGER );
CREATE TABLE item_to_container_orig (item_pid INTEGER, container_pid INTEGER, physical_order INTEGER, UNIQUE (item_pid, container_pid, physical_order));
CREATE TRIGGER trigger_album_artist_insert AFTER INSERT ON album_artist FOR EACH ROW
	BEGIN
		UPDATE album_artist SET
			name_blank = (name = '' OR name IS NULL),
			name_order = (SELECT name_order FROM sort_map WHERE name = IFNULL(new.sort_name, new.name)),
			name_order_section =  (SELECT name_section FROM sort_map WHERE name = IFNULL(new.sort_name, new.name))
			WHERE album_artist.pid = NEW.pid;
	END;
CREATE TRIGGER trigger_album_update_artist_pid AFTER UPDATE OF artist_pid ON album FOR EACH ROW
	BEGIN
		UPDATE album SET
			artist = IFNULL((SELECT name FROM album_artist WHERE album_artist.pid = album.artist_pid), ''),
			sort_artist = (SELECT sort_name FROM album_artist WHERE album_artist.pid = album.artist_pid),
			artist_order_section = IFNULL((SELECT name_order_section FROM album_artist WHERE album_artist.pid = album.artist_pid), '')
			WHERE album.pid = NEW.pid;
	END;
CREATE TRIGGER trigger_item_artist_insert AFTER INSERT ON item_artist FOR EACH ROW
	BEGIN
		UPDATE item_artist SET
			name_blank = (name = '' OR name IS NULL),
			name_order = (SELECT name_order FROM sort_map WHERE name = IFNULL(new.sort_name, new.name)),
			name_order_section =  (SELECT name_section FROM sort_map WHERE name = IFNULL(new.sort_name, new.name))
			WHERE item_artist.pid = NEW.pid;
	END;
CREATE TRIGGER trigger_composer_insert AFTER INSERT ON composer FOR EACH ROW
	BEGIN
		UPDATE composer SET
			name_blank = (name = '' OR name IS NULL),
			name_order_section = iPhoneSortSection(iPhoneSortKey(sort_name))
			WHERE composer.pid = NEW.pid;
	END;
CREATE TRIGGER trigger_genre_insert AFTER INSERT ON genre_map FOR EACH ROW
	BEGIN
		UPDATE genre_map SET
			genre_blank = (genre = '' OR genre IS NULL),
			genre_order_section = iPhoneSortSection(iPhoneSortKey(genre))
			WHERE genre_map.id = NEW.id;
	END;
CREATE TRIGGER trigger_album_insert AFTER INSERT ON album FOR EACH ROW
	BEGIN
		UPDATE album SET
			name_blank = (name = '' OR name IS NULL),
			name_order = (SELECT name_order FROM sort_map WHERE name = IFNULL(new.sort_name, new.name)),
			name_order_section =  (SELECT name_section FROM sort_map WHERE name = IFNULL(new.sort_name, new.name)),
			artist = IFNULL((SELECT name FROM album_artist WHERE album_artist.pid = album.artist_pid), ''),
			sort_artist = (SELECT sort_name FROM album_artist WHERE album_artist.pid = album.artist_pid),
			artist_order_section = IFNULL((SELECT name_order_section FROM album_artist WHERE album_artist.pid = album.artist_pid), '')
			WHERE album.pid = NEW.pid;
	END;
CREATE INDEX iTunesUExistence ON item (is_itunes_u, album_blank);
CREATE INDEX MovieExistence ON item (is_rental, is_movie, is_podcast, is_itunes_u);
CREATE INDEX ItemsInContainer ON item_to_container (container_pid, physical_order, item_pid);
CREATE INDEX ItemGeniusID ON item (genius_id);
CREATE INDEX RemoteUIGenreAlbum ON item (artist, album_order, album_pid, disc_number, track_number, title_order);
CREATE TABLE "sort_map" (name TEXT NOT NULL, name_order INTEGER, name_section INTEGER, sort_key BLOB NOT NULL, UNIQUE (name), UNIQUE (name_order));
CREATE INDEX sort_map_sort_key ON sort_map (sort_key);
CREATE TRIGGER on_update_item_artist_for_compilation AFTER UPDATE OF artist ON item BEGIN UPDATE item SET album_artist = IFNULL(album_artist, 'Artistes divers') WHERE ((item.pid = new.pid) AND (new.is_compilation > 0)) ; END;
CREATE TRIGGER on_update_item_album_artist_for_compilation AFTER UPDATE OF album_artist ON item BEGIN UPDATE item SET album_artist = IFNULL(album_artist, 'Artistes divers') WHERE ((item.pid = new.pid) AND (new.is_compilation > 0)) ; END;
CREATE TRIGGER on_update_item_sort_title AFTER UPDATE OF title, sort_title ON item BEGIN UPDATE item SET title_order = (SELECT name_order FROM sort_map WHERE name = IFNULL(sort_title, title)), title_order_section = (SELECT name_section FROM sort_map WHERE name = IFNULL(sort_title, title)) WHERE item.pid = new.pid ; END;
CREATE TRIGGER on_update_item_sort_artist_for_non_compilation AFTER UPDATE OF artist, sort_artist ON item BEGIN UPDATE item SET artist_order = (SELECT name_order FROM sort_map WHERE name = IFNULL(sort_artist, artist)), artist_order_section = (SELECT name_section FROM sort_map WHERE name = IFNULL(sort_artist, artist)), album_artist_order = (SELECT name_order FROM sort_map WHERE name = IFNULL(IFNULL(sort_album_artist, album_artist), IFNULL(sort_artist, artist))), album_artist_order_section = (SELECT name_section FROM sort_map WHERE name = IFNULL(IFNULL(sort_album_artist, album_artist), IFNULL(sort_artist, artist))) WHERE ((item.pid = new.pid) AND ((new.is_compilation = 0) OR (new.is_compilation IS NULL))) ; END;
CREATE TRIGGER on_update_item_sort_artist_for_compilation AFTER UPDATE OF artist, sort_artist ON item BEGIN UPDATE item SET artist_order = (SELECT name_order FROM sort_map WHERE name = IFNULL(sort_artist, artist)), artist_order_section = (SELECT name_section FROM sort_map WHERE name = IFNULL(sort_artist, artist)), album_artist_order = (SELECT name_order FROM sort_map WHERE name = IFNULL(IFNULL(sort_album_artist, album_artist), 'Artistes divers')), album_artist_order_section = (SELECT name_section FROM sort_map WHERE name = IFNULL(IFNULL(sort_album_artist, album_artist), 'Artistes divers')) WHERE ((item.pid = new.pid) AND (new.is_compilation > 0)) ; END;
CREATE TRIGGER on_update_item_sort_album AFTER UPDATE OF album, sort_album ON item BEGIN UPDATE item SET album_order = (SELECT name_order FROM sort_map WHERE name = IFNULL(sort_album, album)), album_order_section = (SELECT name_section FROM sort_map WHERE name = IFNULL(sort_album, album)) WHERE item.pid = new.pid ; END;
CREATE TRIGGER on_update_item_sort_album_artist_for_non_compilation AFTER UPDATE OF album_artist, sort_album_artist ON item BEGIN UPDATE item SET album_artist_order = (SELECT name_order FROM sort_map WHERE name = IFNULL(IFNULL(sort_album_artist, album_artist), IFNULL(sort_artist, artist))), album_artist_order_section = (SELECT name_section FROM sort_map WHERE name = IFNULL(IFNULL(sort_album_artist, album_artist), IFNULL(sort_artist, artist))) WHERE ((item.pid = new.pid) AND ((new.is_compilation = 0) OR (new.is_compilation IS NULL))) ; END;
CREATE TRIGGER on_update_item_sort_album_artist_for_compilation AFTER UPDATE OF album_artist, sort_album_artist ON item BEGIN UPDATE item SET album_artist_order = (SELECT name_order FROM sort_map WHERE name = IFNULL(IFNULL(sort_album_artist, album_artist), 'Artistes divers')), album_artist_order_section = (SELECT name_section FROM sort_map WHERE name = IFNULL(IFNULL(sort_album_artist, album_artist), 'Artistes divers')) WHERE ((item.pid = new.pid) AND (new.is_compilation > 0)) ; END;
CREATE TRIGGER on_update_item_sort_composer AFTER UPDATE OF composer, sort_composer ON item BEGIN UPDATE item SET composer_order = (SELECT name_order FROM sort_map WHERE name = IFNULL(sort_composer, composer)), composer_order_section = (SELECT name_section FROM sort_map WHERE name = IFNULL(sort_composer, composer)) WHERE item.pid = new.pid ; END;
CREATE TRIGGER on_update_item_genre_id AFTER UPDATE OF genre_id ON item BEGIN UPDATE item SET genre_order = (SELECT name_order FROM sort_map WHERE name = (SELECT genre FROM genre_map where genre_map.id = new.genre_id)), genre_order_section = (SELECT name_section FROM sort_map WHERE name = (SELECT genre FROM genre_map where genre_map.id = new.genre_id)) WHERE item.pid = new.pid ; END;
CREATE TRIGGER on_update_genre_map_genre AFTER UPDATE OF genre ON genre_map BEGIN UPDATE item SET genre_order = (SELECT name_order FROM sort_map WHERE name = new.genre), genre_order_section = (SELECT name_section FROM sort_map WHERE name = new.genre) WHERE item.genre_id = new.id ; END;
CREATE TRIGGER on_insert_genre_map AFTER INSERT ON genre_map BEGIN UPDATE item SET genre_order = (SELECT name_order FROM sort_map WHERE name = new.genre), genre_order_section = (SELECT name_section FROM sort_map WHERE name = new.genre) WHERE item.genre_id = new.id ; END;
CREATE TRIGGER on_delete_genre_map AFTER DELETE ON genre_map BEGIN UPDATE item SET genre_order = 0, genre_order_section = 0 WHERE item.genre_id = old.id ; END;
CREATE TRIGGER on_update_video_info_sort_series_name_or_series_name AFTER UPDATE OF sort_series_name, series_name ON video_info BEGIN UPDATE item SET series_name_order = (SELECT name_order FROM sort_map WHERE name = IFNULL(new.sort_series_name, new.series_name)), series_name_order_section = (SELECT name_section FROM sort_map WHERE name = IFNULL(new.sort_series_name, new.series_name)) WHERE item.pid = new.item_pid ; END;
CREATE TRIGGER on_insert_video_info AFTER INSERT ON video_info BEGIN UPDATE item SET series_name_order = (SELECT name_order FROM sort_map WHERE name = IFNULL(new.sort_series_name, new.series_name)), series_name_order_section = (SELECT name_section FROM sort_map WHERE name = IFNULL(new.sort_series_name, new.series_name)) WHERE item.pid = new.item_pid ; END;
CREATE TRIGGER on_delete_video_info AFTER DELETE ON video_info BEGIN UPDATE item SET series_name_order = NULL, series_name_order_section = NULL WHERE item.pid = old.item_pid ; END;
CREATE TRIGGER create_sort_data_on_item_insert_for_non_compilation AFTER INSERT ON item 
BEGIN 
UPDATE item 
SET 
is_song=((new.media_kind&1)!=0), 
is_audio_book=((new.media_kind&8)!=0), 
is_music_video=((new.media_kind&32)!=0), 
is_movie=((new.media_kind&2)!=0), 
is_tv_show=((new.media_kind&64)!=0), 
is_ringtone=((new.media_kind&16384)!=0), 
is_podcast=((new.media_kind&4)!=0), 
is_rental=((new.media_kind&32768)!=0), 
title_order = (SELECT name_order FROM sort_map WHERE name = IFNULL(new.sort_title, new.title)), 
title_order_section = (SELECT name_section FROM sort_map WHERE name = IFNULL(new.sort_title, new.title)), 
artist_order = (SELECT name_order FROM sort_map WHERE name = IFNULL(new.sort_artist, new.artist)), 
artist_order_section = (SELECT name_section FROM sort_map WHERE name = IFNULL(new.sort_artist, new.artist)), 
album_order = (SELECT name_order FROM sort_map WHERE name = IFNULL(new.sort_album, new.album)), 
album_order_section = (SELECT name_section FROM sort_map WHERE name = IFNULL(new.sort_album, new.album)), album_artist_order = (SELECT name_order FROM sort_map WHERE name = IFNULL(IFNULL(new.sort_album_artist, new.album_artist), IFNULL(new.sort_album, new.album))), 
album_artist_order_section = (SELECT name_section FROM sort_map WHERE name = IFNULL(IFNULL(new.sort_album_artist, new.album_artist), IFNULL(new.sort_artist, artist))), 
composer_order = (SELECT name_order FROM sort_map WHERE name = IFNULL(new.sort_composer, new.composer)), 
composer_order_section = (SELECT name_section FROM sort_map WHERE name = IFNULL(new.sort_composer, new.composer)), 
genre_order = (SELECT name_order FROM sort_map WHERE name = (SELECT genre FROM genre_map where genre_map.id = new.genre_id)), 
genre_order_section = IFNULL((SELECT name_section FROM sort_map WHERE name = (SELECT genre FROM genre_map WHERE genre_map.id = new.genre_id)), 0), 
series_name_order = (SELECT name_order FROM sort_map WHERE name = (SELECT IFNULL(sort_series_name, series_name) FROM video_info WHERE new.pid = video_info.item_pid)), 
series_name_order_section = (SELECT name_section FROM sort_map WHERE name = (SELECT IFNULL(sort_series_name, series_name) FROM video_info WHERE new.pid = video_info.item_pid)) 
WHERE ((item.pid = new.pid) AND ((new.is_compilation = 0) OR (new.is_compilation IS NULL))) ; END;
CREATE TRIGGER create_sort_data_on_item_insert_for_compilation AFTER INSERT ON item 
BEGIN 
UPDATE item 
SET 
is_song=((new.media_kind&1)!=0), 
is_audio_book=((new.media_kind&8)!=0), 
is_music_video=((new.media_kind&32)!=0), 
is_movie=((new.media_kind&2)!=0), 
is_tv_show=((new.media_kind&64)!=0), 
is_ringtone=((new.media_kind&16384)!=0), 
is_podcast=((new.media_kind&4)!=0), 
is_rental=((new.media_kind&32768)!=0), 
album_artist = IFNULL(new.album_artist, 'Artistes divers'), sort_album_artist = IFNULL(new.sort_album_artist, 'Artistes divers'), 
title_order = (SELECT name_order FROM sort_map WHERE name = IFNULL(new.sort_title, new.title)), 
title_order_section = (SELECT name_section FROM sort_map WHERE name = IFNULL(new.sort_title, new.title)), 
artist_order = (SELECT name_order FROM sort_map WHERE name = IFNULL(new.sort_artist, new.artist)), 
artist_order_section = (SELECT name_section FROM sort_map WHERE name = IFNULL(new.sort_artist, new.artist)), 
album_order = (SELECT name_order FROM sort_map WHERE name = IFNULL(new.sort_album, new.album)), 
album_order_section = (SELECT name_section FROM sort_map WHERE name = IFNULL(new.sort_album, new.album)), album_artist_order = (SELECT name_order FROM sort_map WHERE name = IFNULL(IFNULL(new.sort_album_artist, new.album_artist), 'Artistes divers')), 
album_artist_order_section = (SELECT name_section FROM sort_map WHERE name = IFNULL(IFNULL(new.sort_album_artist, new.album_artist), 'Artistes divers')), 
composer_order = (SELECT name_order FROM sort_map WHERE name = IFNULL(new.sort_composer, new.composer)), 
composer_order_section = (SELECT name_section FROM sort_map WHERE name = IFNULL(new.sort_composer, new.composer)), 
genre_order = (SELECT name_order FROM sort_map WHERE name = (SELECT genre FROM genre_map where genre_map.id = new.genre_id)), 
genre_order_section = IFNULL((SELECT name_section FROM sort_map WHERE name = (SELECT genre FROM genre_map where genre_map.id = new.genre_id)), 0), 
series_name_order = (SELECT name_order FROM sort_map WHERE name = (SELECT IFNULL(sort_series_name, series_name) FROM video_info WHERE new.pid = video_info.item_pid)), 
series_name_order_section = (SELECT name_section FROM sort_map WHERE name = (SELECT IFNULL(sort_series_name, series_name) FROM video_info WHERE new.pid = video_info.item_pid)) 
WHERE ((item.pid = new.pid) AND (new.is_compilation != 0)) ; 
END;
CREATE TRIGGER create_icu_sort_data_on_insert_container AFTER INSERT ON container BEGIN UPDATE container SET name_order = new.name WHERE container.pid = new.pid ; END;
CREATE TRIGGER update_icu_name_sort_data_on_update_container AFTER UPDATE of name ON container BEGIN UPDATE container SET name_order = new.name WHERE container.pid = new.pid ; END;
CREATE INDEX ItemDefaultOrdering ON item (title_order, artist_order, album_order, album_pid, disc_number, track_number);
CREATE INDEX ItemAlbumsDefaultOrdering ON item (album_order, album_pid, title_order);
CREATE INDEX ArtistsDefaultOrdering ON item (artist_order, artist_pid, album_pid);
CREATE INDEX AlbumAllArtistsDefaultOrdering ON item (disc_number, track_number, title_order, artist_order);
CREATE INDEX AlbumArtistsDefaultOrdering ON item (album_artist_order, album_order, title_order);
CREATE INDEX ComposersDefaultOrdering ON item (composer_order, album_order, disc_number, track_number, title_order);
CREATE INDEX GenresDefaultOrdering ON item (genre_order);
CREATE INDEX PodcastEpisodesDefaultOrdering ON item (track_number, title_order);
CREATE INDEX SongsItems_Sections ON item (is_song, title_blank, title_order_section);
CREATE INDEX SongArtists_Sections ON item (is_song, artist_blank, artist_order_section, artist_pid);
CREATE INDEX SongAlbums_Sections ON item (is_song, album_blank, album_order_section);
CREATE INDEX SongAlbumArtists_Sections ON item (is_song, album_artist_blank, album_artist_order_section);
CREATE INDEX SongComposers_Sections ON item (is_song, composer_blank, composer_order_section);
CREATE INDEX ArtistItems_Sections ON item (is_song, artist_pid, album_order_section);
CREATE INDEX GenreItems_Sections ON item (is_song, title_blank, genre_id, title_order_section);
CREATE INDEX GenreArtists_Sections ON item (is_song, artist_blank, genre_id, artist_order_section);
CREATE INDEX GenreAlbums_Sections ON item (is_song, album_blank, genre_id, album_order_section);
CREATE INDEX GenreArtistAlbums_Sections ON item (is_song, album_blank, artist_pid, genre_id, album_order_section);
CREATE INDEX PodcastVideosSections ON item (album_pid, is_podcast, is_movie, is_itunes_u);
CREATE INDEX TVShowEpisodes ON item (is_itunes_u, is_tv_show, album_order, album_pid);
CREATE INDEX Rentals ON item (is_rental);
