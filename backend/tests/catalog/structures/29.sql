BEGIN TRANSACTION;
CREATE TABLE artists_asked (
    entry_id INTEGER NOT NULL,
    name_key TEXT NOT NULL,
    language TEXT NOT NULL,
    PRIMARY KEY (entry_id, name_key, language)
) WITHOUT ROWID;
INSERT INTO "artists_asked" VALUES(1,'etienne','nl');
CREATE TABLE artwork_entries (
    work INTEGER NOT NULL,
    entry_id INTEGER NOT NULL,
    -- A user took it off, so that nothing but a user adds it again.
    taken_off INTEGER NOT NULL,
    -- Its place among those of the artwork: first the tags, and then the collections.
    position INTEGER NOT NULL,
    -- Who gave it to the artwork, as JSON, or NULL when its file told it.
    origin TEXT,
    PRIMARY KEY (work, taken_off, position)
) WITHOUT ROWID;
INSERT INTO "artwork_entries" VALUES(1,84,0,0,'{"type": "user"}');
INSERT INTO "artwork_entries" VALUES(1,86,1,3,NULL);
INSERT INTO "artwork_entries" VALUES(2,71,0,0,'{"type": "user"}');
INSERT INTO "artwork_entries" VALUES(2,103,0,1,'{"type": "user"}');
CREATE TABLE artwork_files (
    artwork_id TEXT NOT NULL,
    relative_path TEXT NOT NULL,
    -- The hash of its content. A missing one can have the content that its artwork had
    -- before the other files changed.
    sha256 TEXT NOT NULL,
    file_size INTEGER NOT NULL,
    modified_at REAL NOT NULL,
    missing INTEGER NOT NULL,
    -- What its folder is marked as, or the nearest one around it that has a mark.
    mark TEXT,
    -- Its rank among all present files, which ranks its artwork too when it is the
    -- first one.
    file_order INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (artwork_id, relative_path)
);
INSERT INTO "artwork_files" VALUES('sha256:af98f20fa4f5c2337dcd41f27f10c178b866dac634b3cd89824a8f6dc46adfbe','Sky.png','af98f20fa4f5c2337dcd41f27f10c178b866dac634b3cd89824a8f6dc46adfbe',76,1798409477.5074101,0,NULL,0);
INSERT INTO "artwork_files" VALUES('sha256:eae83205a4258b5d1087c47606acd51be533eb627a38b28f55496e37f3f30231','Holland/Sea.png','eae83205a4258b5d1087c47606acd51be533eb627a38b28f55496e37f3f30231',76,1798409477.5072637,0,'art',1);
INSERT INTO "artwork_files" VALUES('sha256:4219dae5055f508173a48a7d3457fc4c574d623e9e8e2e54d8f7f8ea7052fd13','Holland/Trees.png','4219dae5055f508173a48a7d3457fc4c574d623e9e8e2e54d8f7f8ea7052fd13',76,1798409477.5073376,0,'art',2);
INSERT INTO "artwork_files" VALUES('sha256:5b6cd3377fefbb40884ae4e5957e53bdff835a38e86c405a2f705f43590705e0','Lent out/Moon.png','5b6cd3377fefbb40884ae4e5957e53bdff835a38e86c405a2f705f43590705e0',76,1798534100.5850151,1,NULL,0);
INSERT INTO "artwork_files" VALUES('sha256:af98f20fa4f5c2337dcd41f27f10c178b866dac634b3cd89824a8f6dc46adfbe','Lent out/Sky.png','af98f20fa4f5c2337dcd41f27f10c178b866dac634b3cd89824a8f6dc46adfbe',76,1798534100.5848599,1,NULL,0);
CREATE TABLE artwork_texts (
    work INTEGER NOT NULL,
    -- "title", "description", or "notes", which are the Curator's.
    part TEXT NOT NULL,
    -- Its code, or "und" when it is not known.
    language TEXT NOT NULL,
    -- Empty where a user cleared it in this language.
    text TEXT NOT NULL,
    -- Who gave it, as JSON.
    origin TEXT NOT NULL,
    -- The language of the text that this is a translation of, if it is one.
    made_from TEXT,
    -- That text changed since, or this one is of an earlier match. Never for what a user
    -- typed.
    outdated INTEGER NOT NULL,
    -- The Curator found the text that it was made from right in this language too.
    kept INTEGER NOT NULL,
    -- It is a title that is only the name of a file, for want of a better one.
    from_name INTEGER NOT NULL,
    -- It names something that is hidden from the Curator, so it is not translated.
    held_back INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (work, part, language)
) WITHOUT ROWID;
INSERT INTO "artwork_texts" VALUES(1,'title','und','Sky','{"type": "file"}',NULL,0,0,1,0);
INSERT INTO "artwork_texts" VALUES(2,'description','en','Ships that leave.','{"type": "user"}',NULL,0,0,0,0);
INSERT INTO "artwork_texts" VALUES(2,'description','nl','','{"type": "user"}',NULL,0,0,0,0);
INSERT INTO "artwork_texts" VALUES(2,'title','en','Zeegezicht','{"type": "user"}',NULL,0,0,0,0);
INSERT INTO "artwork_texts" VALUES(2,'title','nl','Zee','{"type": "user"}',NULL,0,0,0,0);
INSERT INTO "artwork_texts" VALUES(2,'title','und','Sea','{"type": "file"}',NULL,0,0,1,0);
INSERT INTO "artwork_texts" VALUES(3,'notes','en','Found it.','{"type": "curator"}',NULL,0,0,0,0);
INSERT INTO "artwork_texts" VALUES(3,'title','und','Trees','{"type": "file"}',NULL,0,0,1,0);
INSERT INTO "artwork_texts" VALUES(4,'title','und','Moon','{"type": "file"}',NULL,0,0,1,0);
CREATE TABLE artworks (
    -- What artwork_entries knows it by, which is short and stays when its file changes or
    -- goes missing. No missing one has the number of another artwork.
    number INTEGER PRIMARY KEY,
    id TEXT NOT NULL UNIQUE,
    sha256 TEXT NOT NULL,
    relative_path TEXT NOT NULL,
    year INTEGER,
    favorite INTEGER NOT NULL,
    width INTEGER,
    height INTEGER,
    orientation INTEGER,
    format TEXT,
    file_size INTEGER NOT NULL,
    modified_at REAL NOT NULL,
    catalog_order INTEGER NOT NULL DEFAULT 0,
    period TEXT NOT NULL,
    -- Its titles in every language, to search in, each on a line. The names of its artist
    -- are in entry_texts.
    search_text TEXT NOT NULL,
    -- The names and folders of all its files, to search in too.
    search_paths TEXT NOT NULL DEFAULT '',
    -- The entries of its artist and its style. Its tags and collections are in
    -- artwork_entries.
    artist_id INTEGER,
    style_id INTEGER,
    -- What it is: what its folder gives it, or what a user chose.
    kind TEXT NOT NULL,
    curation_status TEXT NOT NULL,
    -- Its details come from a match that no picture confirmed.
    match_not_confirmed INTEGER NOT NULL DEFAULT 0,
    -- Last, because filters and the wall do not read what is below.
    folder_kind TEXT NOT NULL,
    -- Those of its artist, year, style, and kind, as a JSON object. Those of its texts
    -- are with them.
    origins TEXT NOT NULL,
    -- What Artwall tells below the Curator's notes, as a JSON list of codes. A reason of
    -- the Curator in them is an object with its words by language.
    artwalls_notes TEXT NOT NULL DEFAULT '[]',
    -- What the Curator's latest task on it did, as a JSON list of codes, or of
    -- sentences from before those.
    curator_steps TEXT NOT NULL DEFAULT '[]',
    -- The results that the Curator considered without a match, as a JSON list. Why each
    -- is another work is an object with the words by language.
    curator_candidates TEXT NOT NULL DEFAULT '[]',
    -- The files whose names told the title, the artist, or the year, as a JSON object.
    names_read TEXT NOT NULL DEFAULT '{}',
    UNIQUE (relative_path)
);
INSERT INTO "artworks" VALUES(1,'sha256:af98f20fa4f5c2337dcd41f27f10c178b866dac634b3cd89824a8f6dc46adfbe','af98f20fa4f5c2337dcd41f27f10c178b866dac634b3cd89824a8f6dc46adfbe','Sky.png',NULL,1,4,4,NULL,'PNG',76,1798409477.5074101,0,'no-year','sky','sky.png',NULL,NULL,'other','checked-by-you',0,'other','{}','[]','[]','[]','{"title": "Sky.png"}');
INSERT INTO "artworks" VALUES(2,'sha256:eae83205a4258b5d1087c47606acd51be533eb627a38b28f55496e37f3f30231','eae83205a4258b5d1087c47606acd51be533eb627a38b28f55496e37f3f30231','Holland/Sea.png',1887,0,4,3,NULL,'PNG',76,1798409477.5072637,1,'1880-1889','zeegezicht
sea
zee','holland/sea.png',104,NULL,'art','checked-by-you',0,'art','{"fields": {"artist": {"type": "user"}, "year": {"type": "user"}}}','[]','[]','[]','{"title": "Holland/Sea.png"}');
INSERT INTO "artworks" VALUES(3,'sha256:4219dae5055f508173a48a7d3457fc4c574d623e9e8e2e54d8f7f8ea7052fd13','4219dae5055f508173a48a7d3457fc4c574d623e9e8e2e54d8f7f8ea7052fd13','Holland/Trees.png',NULL,0,3,4,NULL,'PNG',76,1798409477.5073376,2,'no-year','trees','holland/trees.png',NULL,NULL,'art','waiting',1,'art','{}','[{"code": "file-calls-it-otherwise", "values": {"own": "Trees", "other": "Bomen"}}, {"code": "match-without-picture", "values": {"source": "Wikidata"}}, {"code": "no-style-fits", "values": {"why": {"en": "It is a photo."}}}, {"code": "gave-up-after-time", "values": {}}]','[{"code": "details-read", "values": {"title": "Trees"}}]','[]','{"title": "Holland/Trees.png"}');
CREATE TABLE catalog_commit (
    committed_at REAL NOT NULL,
    count INTEGER NOT NULL
);
INSERT INTO "catalog_commit" VALUES(1798534100.7730451,3);
CREATE TABLE curator_queue (
    artwork_id TEXT PRIMARY KEY,
    -- 0 for works that a user asked to curate again, 1 for works that a user
    -- chose, and 2 for the rest, which go in the order of the wall.
    place INTEGER NOT NULL,
    -- When they were added within their place; works added together share it.
    added INTEGER NOT NULL,
    tries INTEGER NOT NULL DEFAULT 0,
    -- The Curator is curating it now. Nothing is busy after a restart.
    busy INTEGER NOT NULL DEFAULT 0,
    -- What the Curator is to look at, as a JSON list, or NULL for everything.
    choices TEXT,
    -- The curation status that the work had before it waited, which it keeps
    -- when a new run finds no match.
    earlier TEXT NOT NULL DEFAULT 'not-curated',
    -- It was added after the last order for translations was done. Once it has its turn,
    -- that order is not what the Curator did last any more.
    after_order INTEGER NOT NULL DEFAULT 1
);
INSERT INTO "curator_queue" VALUES('sha256:4219dae5055f508173a48a7d3457fc4c574d623e9e8e2e54d8f7f8ea7052fd13',0,1,0,0,NULL,'curated',1);
CREATE TABLE curator_run (
    one INTEGER PRIMARY KEY CHECK (one = 1),
    started INTEGER NOT NULL,
    paused INTEGER NOT NULL
);
INSERT INTO "curator_run" VALUES(1,1,1);
CREATE TABLE deletion_commits (
    id TEXT PRIMARY KEY,
    artwork_id TEXT NOT NULL,
    sha256 TEXT NOT NULL
);
CREATE TABLE earlier_names (
    list_name TEXT NOT NULL,
    name_key TEXT NOT NULL,
    entry_id INTEGER,
    PRIMARY KEY (list_name, name_key)
);
INSERT INTO "earlier_names" VALUES('tag','evening',84);
INSERT INTO "earlier_names" VALUES('tag','nacht',84);
INSERT INTO "earlier_names" VALUES('tag','night',84);
INSERT INTO "earlier_names" VALUES('tag','snow',NULL);
INSERT INTO "earlier_names" VALUES('tag','sneeuw',NULL);
INSERT INTO "earlier_names" VALUES('collection','old name',107);
INSERT INTO "earlier_names" VALUES('style','cubism',NULL);
INSERT INTO "earlier_names" VALUES('style','kubisme',NULL);
CREATE TABLE ended_orders (
    language TEXT PRIMARY KEY,
    -- How many works and names got something from it, without those that failed.
    works INTEGER NOT NULL,
    names INTEGER NOT NULL,
    -- How long it took, or NULL when nobody knows.
    seconds REAL,
    -- It is what the page tells of once nothing waits: no work had its turn since that
    -- was added to be curated after it. One work translated on its page changes nothing.
    is_latest INTEGER NOT NULL
) WITHOUT ROWID;
INSERT INTO "ended_orders" VALUES('en',2,1,90.0,0);
CREATE TABLE entry_texts (
    entry_id INTEGER NOT NULL,
    -- "name" or "sentence".
    part TEXT NOT NULL,
    -- Its code, or "und" when it is not known.
    language TEXT NOT NULL,
    -- Empty for a sentence that a user cleared in this language.
    text TEXT NOT NULL,
    -- What the spellings of a name have in common. NULL for a sentence.
    name_key TEXT,
    -- A name without capitals and accents, to search in. NULL for a sentence.
    search_text TEXT,
    -- Who gave it, as JSON.
    origin TEXT NOT NULL,
    -- The language of the text that this is a translation of, if it is one.
    made_from TEXT,
    -- That text changed since. Never for what a user typed.
    outdated INTEGER NOT NULL,
    PRIMARY KEY (entry_id, part, language)
) WITHOUT ROWID;
INSERT INTO "entry_texts" VALUES(1,'name','en','Abstract','abstract','abstract','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(1,'name','nl','Abstracte kunst','abstracte kunst','abstracte kunst','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(1,'sentence','en','Shapes, colours and lines that stand for themselves rather than for things in the world.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(1,'sentence','nl','Vormen, kleuren en lijnen die op zichzelf staan en geen dingen uit de wereld voorstellen.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(2,'name','en','Abstract Expressionism','abstract expressionism','abstract expressionism','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(2,'name','nl','Abstract expressionisme','abstract expressionisme','abstract expressionisme','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(2,'sentence','en','Large, gestural or colour-field paintings from New York after 1945, such as Pollock and Rothko.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(2,'sentence','nl','Grote schilderijen met wilde gebaren of kleurvlakken, uit New York na 1945, zoals van Pollock en Rothko.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(3,'name','en','Academic Art','academic art','academic art','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(3,'name','nl','Academische kunst','academische kunst','academische kunst','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(3,'sentence','en','Polished, carefully finished paintings in the manner taught by the European academies of the 1800s.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(3,'sentence','nl','Glad en zorgvuldig afgewerkte schilderijen, zoals de Europese academies die in de negentiende eeuw leerden maken.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(4,'name','en','Ancient Art','ancient art','ancient art','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(4,'name','nl','Kunst uit de oudheid','kunst uit de oudheid','kunst uit de oudheid','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(4,'sentence','en','Art from ancient Egypt, Greece, Rome and the other early civilisations.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(4,'sentence','nl','Kunst uit het oude Egypte, Griekenland, Rome en de andere vroege beschavingen.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(5,'name','en','Art Deco','art deco','art deco','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(5,'name','nl','Art deco','art deco','art deco','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(5,'sentence','en','Sleek, geometric and glamorous art and design from the 1920s and 1930s.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(5,'sentence','nl','Strakke, geometrische en luxueuze kunst en vormgeving uit de jaren 1920 en 1930.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(6,'name','en','Art Nouveau','art nouveau','art nouveau','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(6,'name','nl','Art nouveau','art nouveau','art nouveau','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(6,'sentence','en','Flowing lines, plants and ornament from about 1890 to 1910, such as Mucha and the posters of Paris.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(6,'sentence','nl','Vloeiende lijnen, planten en versieringen van ongeveer 1890 tot 1910, zoals van Mucha en op de affiches van Parijs.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(7,'name','en','Arts and Crafts','arts and crafts','arts and crafts','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(7,'name','nl','Arts and Crafts','arts and crafts','arts and crafts','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(7,'sentence','en','Handmade design and illustration from Britain around 1860 to 1910, such as William Morris.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(7,'sentence','nl','Met de hand gemaakte vormgeving en illustraties uit Groot-Brittannië, van ongeveer 1860 tot 1910, zoals van William Morris.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(8,'name','en','Barbizon School','barbizon school','barbizon school','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(8,'name','nl','School van Barbizon','school van barbizon','school van barbizon','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(8,'sentence','en','Quiet, truthful French landscapes from about 1830 to 1870, often of the forest of Fontainebleau.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(8,'sentence','nl','Rustige, natuurgetrouwe Franse landschappen van ongeveer 1830 tot 1870, vaak van het bos van Fontainebleau.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(9,'name','en','Baroque','baroque','baroque','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(9,'name','nl','Barok','barok','barok','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(9,'sentence','en','Dramatic light, movement and rich detail from the 1600s, such as Caravaggio and Rubens.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(9,'sentence','nl','Dramatisch licht, beweging en veel details uit de zeventiende eeuw, zoals bij Caravaggio en Rubens.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(10,'name','en','Bauhaus','bauhaus','bauhaus','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(10,'name','nl','Bauhaus','bauhaus','bauhaus','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(10,'sentence','en','Clean, geometric art and design from the German school of the 1920s and those it taught.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(10,'sentence','nl','Heldere, geometrische kunst en vormgeving van de Duitse school uit de jaren 1920 en van wie daar les had.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(11,'name','en','Byzantine','byzantine','byzantine','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(11,'name','nl','Byzantijnse kunst','byzantijnse kunst','byzantijnse kunst','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(11,'sentence','en','Solemn religious images on gold from the Eastern Roman Empire, such as icons and mosaics.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(11,'sentence','nl','Plechtige religieuze beelden op goud uit het Oost-Romeinse Rijk, zoals iconen en mozaïeken.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(12,'name','en','Chinese Painting','chinese painting','chinese painting','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(12,'name','nl','Chinese schilderkunst','chinese schilderkunst','chinese schilderkunst','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(12,'sentence','en','Ink and colour on silk or paper in the Chinese tradition, often mountains, water, birds and flowers.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(12,'sentence','nl','Inkt en kleur op zijde of papier in de Chinese traditie, vaak met bergen, water, vogels en bloemen.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(13,'name','en','Contemporary Art','contemporary art','contemporary art','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(13,'name','nl','Hedendaagse kunst','hedendaagse kunst','hedendaagse kunst','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(13,'sentence','en','Art made from about 1970 until today that fits none of the other styles.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(13,'sentence','nl','Kunst van ongeveer 1970 tot nu die bij geen van de andere stijlen past.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(15,'name','en','Dada','dada','dada','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(15,'name','nl','Dada','dada','dada','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(15,'sentence','en','Playful, absurd art that mocked art itself, from about 1916 to 1924.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(15,'sentence','nl','Speelse, absurde kunst die de kunst zelf bespotte, van ongeveer 1916 tot 1924.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(16,'name','en','De Stijl','de stijl','de stijl','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(16,'name','nl','De Stijl','de stijl','de stijl','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(16,'sentence','en','Straight lines, right angles and primary colours from the Netherlands after 1917, such as Mondrian.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(16,'sentence','nl','Rechte lijnen, rechte hoeken en primaire kleuren uit Nederland na 1917, zoals van Mondriaan.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(17,'name','en','Dutch Golden Age','dutch golden age','dutch golden age','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(17,'name','nl','Gouden Eeuw','gouden eeuw','gouden eeuw','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(17,'sentence','en','Paintings from the Dutch Republic in the 1600s: interiors, portraits, still lifes, seas and landscapes.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(17,'sentence','nl','Schilderijen uit de Nederlandse Republiek in de zeventiende eeuw: interieurs, portretten, stillevens, zeeën en landschappen.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(18,'name','en','Early Renaissance','early renaissance','early renaissance','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(18,'name','nl','Vroegrenaissance','vroegrenaissance','vroegrenaissance','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(18,'sentence','en','Italian art of the 1400s that discovered perspective, such as Botticelli and Fra Angelico.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(18,'sentence','nl','Italiaanse kunst uit de vijftiende eeuw die het perspectief ontdekte, zoals van Botticelli en Fra Angelico.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(19,'name','en','Expressionism','expressionism','expressionism','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(19,'name','nl','Expressionisme','expressionisme','expressionisme','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(19,'sentence','en','Strong colours and distorted forms that show a feeling more than how things look, mostly German, about 1905 to 1925.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(19,'sentence','nl','Felle kleuren en vervormde figuren die eerder een gevoel tonen dan hoe iets eruitziet, vooral Duits, van ongeveer 1905 tot 1925.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(20,'name','en','Fauvism','fauvism','fauvism','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(20,'name','nl','Fauvisme','fauvisme','fauvisme','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(20,'sentence','en','Wild, unnatural colour laid on boldly, such as Matisse and Derain, about 1905 to 1910.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(20,'sentence','nl','Wilde, onnatuurlijke kleuren in brede streken, zoals bij Matisse en Derain, van ongeveer 1905 tot 1910.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(21,'name','en','Folk Art','folk art','folk art','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(21,'name','nl','Volkskunst','volkskunst','volkskunst','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(21,'sentence','en','Decorative, traditional art by makers without an academic training.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(21,'sentence','nl','Versierende, traditionele kunst van makers zonder academische opleiding.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(22,'name','en','Futurism','futurism','futurism','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(22,'name','nl','Futurisme','futurisme','futurisme','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(22,'sentence','en','Speed, machines and movement, from Italy about 1909 to 1920.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(22,'sentence','nl','Snelheid, machines en beweging, uit Italië, van ongeveer 1909 tot 1920.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(23,'name','en','Gothic','gothic','gothic','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(23,'name','nl','Gotiek','gotiek','gotiek','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(23,'sentence','en','Religious art of the Middle Ages, about 1150 to 1400, with gold, slender figures and stained glass.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(23,'sentence','nl','Religieuze kunst uit de middeleeuwen, van ongeveer 1150 tot 1400, met goud, slanke figuren en glas-in-lood.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(24,'name','en','High Renaissance','high renaissance','high renaissance','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(24,'name','nl','Hoogrenaissance','hoogrenaissance','hoogrenaissance','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(24,'sentence','en','Balanced, harmonious Italian art from about 1490 to 1530, such as Leonardo, Raphael and Michelangelo.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(24,'sentence','nl','Evenwichtige, harmonieuze Italiaanse kunst van ongeveer 1490 tot 1530, zoals van Leonardo, Rafaël en Michelangelo.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(25,'name','en','Impressionism','impressionism','impressionism','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(25,'name','nl','Impressionisme','impressionisme','impressionisme','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(25,'sentence','en','Quick, visible brushwork, everyday scenes and changing light, mostly in France from about 1860 to 1890.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(25,'sentence','nl','Snelle, zichtbare penseelstreken, alledaagse taferelen en wisselend licht, vooral uit Frankrijk van ongeveer 1860 tot 1890.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(26,'name','en','Mannerism','mannerism','mannerism','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(26,'name','nl','Maniërisme','maniërisme','manierisme','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(26,'sentence','en','Elegant, stretched figures and unusual colours after the High Renaissance, about 1520 to 1600.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(26,'sentence','nl','Elegante, uitgerekte figuren en ongewone kleuren na de hoogrenaissance, van ongeveer 1520 tot 1600.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(27,'name','en','Minimalism','minimalism','minimalism','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(27,'name','nl','Minimalisme','minimalisme','minimalisme','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(27,'sentence','en','Very little: plain shapes, flat colour and repetition, from the 1960s on.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(27,'sentence','nl','Heel weinig: eenvoudige vormen, egale kleuren en herhaling, vanaf de jaren 1960.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(28,'name','en','Modernism','modernism','modernism','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(28,'name','nl','Modernisme','modernisme','modernisme','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(28,'sentence','en','Art from about 1900 to 1970 that broke with tradition and fits none of the narrower styles.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(28,'sentence','nl','Kunst van ongeveer 1900 tot 1970 die met de traditie brak en bij geen van de nauwere stijlen past.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(29,'name','en','Naïve Art','naïve art','naive art','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(29,'name','nl','Naïeve kunst','naïeve kunst','naieve kunst','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(29,'sentence','en','Simple, direct pictures with bright colours and little perspective, such as Henri Rousseau.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(29,'sentence','nl','Eenvoudige, directe beelden met heldere kleuren en weinig perspectief, zoals van Henri Rousseau.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(30,'name','en','Natural History','natural history','natural history','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(30,'name','nl','Natuurlijke historie','natuurlijke historie','natuurlijke historie','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(30,'sentence','en','Accurate drawings and prints of plants, animals and birds, made to study them.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(30,'sentence','nl','Nauwkeurige tekeningen en prenten van planten, dieren en vogels, gemaakt om ze te bestuderen.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(31,'name','en','Neoclassicism','neoclassicism','neoclassicism','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(31,'name','nl','Neoclassicisme','neoclassicisme','neoclassicisme','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(31,'sentence','en','Calm, clear art modelled on ancient Greece and Rome, from about 1760 to 1830.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(31,'sentence','nl','Rustige, heldere kunst naar het voorbeeld van het oude Griekenland en Rome, van ongeveer 1760 tot 1830.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(32,'name','en','Neo-Impressionism','neo-impressionism','neo-impressionism','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(32,'name','nl','Neo-impressionisme','neo-impressionisme','neo-impressionisme','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(32,'sentence','en','Small dots or strokes of pure colour side by side, such as Seurat and Signac.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(32,'sentence','nl','Kleine stippen of streepjes van zuivere kleur naast elkaar, zoals van Seurat en Signac.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(33,'name','en','Northern Renaissance','northern renaissance','northern renaissance','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(33,'name','nl','Noordelijke renaissance','noordelijke renaissance','noordelijke renaissance','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(33,'sentence','en','Detailed art from the Low Countries and Germany in the 1400s and 1500s, such as Van Eyck and Dürer.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(33,'sentence','nl','Gedetailleerde kunst uit de Lage Landen en Duitsland in de vijftiende en zestiende eeuw, zoals van Van Eyck en Dürer.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(34,'name','en','Pop Art','pop art','pop art','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(34,'name','nl','Popart','popart','popart','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(34,'sentence','en','Images from advertising, comics and everyday things, from the 1950s and 1960s.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(34,'sentence','nl','Beelden uit reclame, strips en alledaagse dingen, uit de jaren 1950 en 1960.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(35,'name','en','Post-Impressionism','post-impressionism','post-impressionism','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(35,'name','nl','Postimpressionisme','postimpressionisme','postimpressionisme','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(35,'sentence','en','After Impressionism: strong colour, firm outlines and personal expression, such as Van Gogh, Cézanne and Gauguin.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(35,'sentence','nl','Na het impressionisme: sterke kleuren, stevige contouren en een persoonlijke stijl, zoals van Van Gogh, Cézanne en Gauguin.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(36,'name','en','Pre-Raphaelite','pre-raphaelite','pre-raphaelite','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(36,'name','nl','Prerafaëlieten','prerafaëlieten','prerafaelieten','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(36,'sentence','en','Bright, detailed British paintings of legends and poems, from about 1848 to 1900.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(36,'sentence','nl','Heldere, gedetailleerde Britse schilderijen van legenden en gedichten, van ongeveer 1848 tot 1900.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(37,'name','en','Realism','realism','realism','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(37,'name','nl','Realisme','realisme','realisme','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(37,'sentence','en','Ordinary people and places shown as they are, without making them prettier, mostly 1840 to 1880.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(37,'sentence','nl','Gewone mensen en plekken zoals ze zijn, zonder ze mooier te maken, vooral van 1840 tot 1880.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(38,'name','en','Rococo','rococo','rococo','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(38,'name','nl','Rococo','rococo','rococo','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(38,'sentence','en','Light, playful and ornate art of the 1700s, with soft colours, gardens and parties.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(38,'sentence','nl','Lichte, speelse en sierlijke kunst uit de achttiende eeuw, met zachte kleuren, tuinen en feesten.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(39,'name','en','Romanticism','romanticism','romanticism','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(39,'name','nl','Romantiek','romantiek','romantiek','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(39,'sentence','en','Strong feeling and the power of nature, from about 1790 to 1850, such as Turner and Friedrich.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(39,'sentence','nl','Sterke gevoelens en de kracht van de natuur, van ongeveer 1790 tot 1850, zoals bij Turner en Friedrich.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(40,'name','en','Shin-hanga','shin-hanga','shin-hanga','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(40,'name','nl','Shin-hanga','shin-hanga','shin-hanga','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(40,'sentence','en','Japanese woodblock prints from about 1915 to 1960 that renewed ukiyo-e with Western light, such as Hasui.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(40,'sentence','nl','Japanse houtsneden van ongeveer 1915 tot 1960 die ukiyo-e vernieuwden met westers licht, zoals van Hasui.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(41,'name','en','Surrealism','surrealism','surrealism','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(41,'name','nl','Surrealisme','surrealisme','surrealisme','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(41,'sentence','en','Dreamlike, impossible scenes from the 1920s on, such as Dalí and Magritte.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(41,'sentence','nl','Droomachtige, onmogelijke taferelen vanaf de jaren 1920, zoals van Dalí en Magritte.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(42,'name','en','Symbolism','symbolism','symbolism','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(42,'name','nl','Symbolisme','symbolisme','symbolisme','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(42,'sentence','en','Mysterious images of ideas, dreams and moods, from about 1880 to 1910.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(42,'sentence','nl','Mysterieuze beelden van ideeën, dromen en stemmingen, van ongeveer 1880 tot 1910.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(43,'name','en','Ukiyo-e','ukiyo-e','ukiyo-e','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(43,'name','nl','Ukiyo-e','ukiyo-e','ukiyo-e','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(43,'sentence','en','Japanese woodblock prints and paintings of the Edo period, about 1600 to 1868.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(43,'sentence','nl','Japanse houtsneden en schilderijen uit de Edoperiode, van ongeveer 1600 tot 1868.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(44,'name','en','landscape','landscape','landscape','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(44,'name','nl','landschap','landschap','landschap','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(44,'sentence','en','Open country, fields, hills or valleys are the main subject.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(44,'sentence','nl','Het open land, met velden, heuvels of dalen, is het hoofdonderwerp.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(45,'name','en','seascape','seascape','seascape','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(45,'name','nl','zeegezicht','zeegezicht','zeegezicht','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(45,'sentence','en','The sea or the coast is the main subject.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(45,'sentence','nl','De zee of de kust is het hoofdonderwerp.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(46,'name','en','harbour','harbour','harbour','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(46,'name','nl','haven','haven','haven','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(46,'sentence','en','Ships at a quay, a port or a harbour town.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(46,'sentence','nl','Schepen aan een kade, een haven of een havenstad.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(47,'name','en','river','river','river','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(47,'name','nl','rivier','rivier','rivier','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(47,'sentence','en','A river, a canal or a stream plays a large part.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(47,'sentence','nl','Een rivier, kanaal of beek speelt een grote rol.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(48,'name','en','lake','lake','lake','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(48,'name','nl','meer','meer','meer','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(48,'sentence','en','A lake or a pond plays a large part.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(48,'sentence','nl','Een meer of vijver speelt een grote rol.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(49,'name','en','mountains','mountains','mountains','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(49,'name','nl','bergen','bergen','bergen','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(49,'sentence','en','Mountains or high hills fill much of the picture.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(49,'sentence','nl','Bergen of hoge heuvels vullen een groot deel van het beeld.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(50,'name','en','forest','forest','forest','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(50,'name','nl','bos','bos','bos','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(50,'sentence','en','Woods, trees or the inside of a forest.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(50,'sentence','nl','Bossen, bomen of het binnenste van een bos.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(51,'name','en','garden','garden','garden','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(51,'name','nl','tuin','tuin','tuin','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(51,'sentence','en','A garden or a park, planted by people.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(51,'sentence','nl','Een tuin of park, door mensen aangelegd.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(52,'name','en','flowers','flowers','flowers','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(52,'name','nl','bloemen','bloemen','bloemen','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(52,'sentence','en','Flowers are the subject, in a vase, a field or a garden.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(52,'sentence','nl','Bloemen zijn het onderwerp, in een vaas, een veld of een tuin.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(53,'name','en','still life','still life','still life','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(53,'name','nl','stilleven','stilleven','stilleven','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(53,'sentence','en','Things on a table or a shelf, such as fruit, flowers, vessels or books.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(53,'sentence','nl','Dingen op een tafel of plank, zoals fruit, bloemen, vaatwerk of boeken.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(54,'name','en','food and drink','food and drink','food and drink','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(54,'name','nl','eten en drinken','eten en drinken','eten en drinken','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(54,'sentence','en','Meals, markets, fruit, wine or people eating and drinking.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(54,'sentence','nl','Maaltijden, markten, fruit, wijn of mensen die eten en drinken.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(55,'name','en','portrait','portrait','portrait','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(55,'name','nl','portret','portret','portret','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(55,'sentence','en','One or a few people shown to be recognised, mostly by their face.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(55,'sentence','nl','Een of enkele mensen, herkenbaar afgebeeld, meestal vooral hun gezicht.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(56,'name','en','self-portrait','self-portrait','self-portrait','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(56,'name','nl','zelfportret','zelfportret','zelfportret','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(56,'sentence','en','The artist shows themself.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(56,'sentence','nl','De kunstenaar beeldt zichzelf af.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(57,'name','en','figures','figures','figures','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(57,'name','nl','figuren','figuren','figuren','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(57,'sentence','en','People are the main subject, but not as a portrait.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(57,'sentence','nl','Mensen zijn het hoofdonderwerp, maar niet als portret.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(58,'name','en','nude','nude','nude','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(58,'name','nl','naakt','naakt','naakt','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(58,'sentence','en','A person without clothes is the subject.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(58,'sentence','nl','Een mens zonder kleren is het onderwerp.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(59,'name','en','children','children','children','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(59,'name','nl','kinderen','kinderen','kinderen','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(59,'sentence','en','Children play an important part.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(59,'sentence','nl','Kinderen spelen een belangrijke rol.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(60,'name','en','people at work','people at work','people at work','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(60,'name','nl','werkende mensen','werkende mensen','werkende mensen','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(60,'sentence','en','People working, such as farmers, fishermen, craftsmen or servants.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(60,'sentence','nl','Mensen aan het werk, zoals boeren, vissers, ambachtslieden of bedienden.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(61,'name','en','animals','animals','animals','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(61,'name','nl','dieren','dieren','dieren','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(61,'sentence','en','Animals are the main subject, wild or tame.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(61,'sentence','nl','Dieren zijn het hoofdonderwerp, wild of tam.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(62,'name','en','birds','birds','birds','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(62,'name','nl','vogels','vogels','vogels','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(62,'sentence','en','One or more birds are the main subject.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(62,'sentence','nl','Een of meer vogels zijn het hoofdonderwerp.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(63,'name','en','horses','horses','horses','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(63,'name','nl','paarden','paarden','paarden','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(63,'sentence','en','Horses play an important part.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(63,'sentence','nl','Paarden spelen een belangrijke rol.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(64,'name','en','dogs','dogs','dogs','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(64,'name','nl','honden','honden','honden','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(64,'sentence','en','Dogs play an important part.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(64,'sentence','nl','Honden spelen een belangrijke rol.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(65,'name','en','cats','cats','cats','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(65,'name','nl','katten','katten','katten','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(65,'sentence','en','Cats play an important part.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(65,'sentence','nl','Katten spelen een belangrijke rol.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(66,'name','en','city','city','city','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(66,'name','nl','stadsgezicht','stadsgezicht','stadsgezicht','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(66,'sentence','en','Streets, squares, rooftops or the skyline of a town or city.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(66,'sentence','nl','Straten, pleinen, daken of de skyline van een stad.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(67,'name','en','street scene','street scene','street scene','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(67,'name','nl','straattafereel','straattafereel','straattafereel','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(67,'sentence','en','Everyday life on a street, with people passing by.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(67,'sentence','nl','Het dagelijks leven op straat, met voorbijgangers.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(68,'name','en','architecture','architecture','architecture','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(68,'name','nl','architectuur','architectuur','architectuur','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(68,'sentence','en','Buildings are the main subject, inside or out.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(68,'sentence','nl','Gebouwen zijn het hoofdonderwerp, van binnen of van buiten.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(69,'name','en','interior','interior','interior','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(69,'name','nl','interieur','interieur','interieur','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(69,'sentence','en','The inside of a room or a house.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(69,'sentence','nl','De binnenkant van een kamer of een huis.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(70,'name','en','village','village','village','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(70,'name','nl','dorp','dorp','dorp','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(70,'sentence','en','A village or small houses in the country.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(70,'sentence','nl','Een dorp of kleine huizen op het platteland.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(71,'name','en','boats','boats','boats','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(71,'name','nl','boten','boten','boten','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(71,'sentence','en','Boats or ships are an important part of the picture.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(71,'sentence','nl','Boten of schepen zijn een belangrijk deel van het beeld.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(72,'name','en','religious scene','religious scene','religious scene','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(72,'name','nl','religieus tafereel','religieus tafereel','religieus tafereel','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(72,'sentence','en','A story or a figure from a religion, such as the Bible or the lives of saints.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(72,'sentence','nl','Een verhaal of figuur uit een religie, zoals uit de Bijbel of de levens van heiligen.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(73,'name','en','mythology','mythology','mythology','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(73,'name','nl','mythologie','mythologie','mythologie','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(73,'sentence','en','Gods, heroes or legends, such as those of Greece and Rome.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(73,'sentence','nl','Goden, helden of legenden, zoals die van Griekenland en Rome.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(74,'name','en','historical scene','historical scene','historical scene','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(74,'name','nl','historisch tafereel','historisch tafereel','historisch tafereel','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(74,'sentence','en','An event from history, such as a battle or a coronation.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(74,'sentence','nl','Een gebeurtenis uit de geschiedenis, zoals een veldslag of een kroning.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(75,'name','en','music and dance','music and dance','music and dance','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(75,'name','nl','muziek en dans','muziek en dans','muziek en dans','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(75,'sentence','en','People making music, dancing or watching a performance.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(75,'sentence','nl','Mensen die muziek maken, dansen of naar een voorstelling kijken.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(76,'name','en','spring','spring','spring','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(76,'name','nl','lente','lente','lente','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(76,'sentence','en','Blossom, fresh green and the first warm days.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(76,'sentence','nl','Bloesem, fris groen en de eerste warme dagen.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(77,'name','en','summer','summer','summer','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(77,'name','nl','zomer','zomer','zomer','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(77,'sentence','en','Full leaves, ripe fields and strong sunlight.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(77,'sentence','nl','Volle bomen, rijpe velden en fel zonlicht.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(78,'name','en','autumn','autumn','autumn','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(78,'name','nl','herfst','herfst','herfst','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(78,'sentence','en','Coloured leaves, harvests and the end of the year.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(78,'sentence','nl','Gekleurde bladeren, de oogst en het einde van het jaar.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(79,'name','en','winter','winter','winter','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(79,'name','nl','winter','winter','winter','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(79,'sentence','en','Bare trees, cold and short days.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(79,'sentence','nl','Kale bomen, kou en korte dagen.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(81,'name','en','dawn','dawn','dawn','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(81,'name','nl','dageraad','dageraad','dageraad','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(81,'sentence','en','Sunrise or the first light of the day.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(81,'sentence','nl','Zonsopkomst of het eerste licht van de dag.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(82,'name','en','morning','morning','morning','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(82,'name','nl','ochtend','ochtend','ochtend','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(82,'sentence','en','The cool, clear light of the morning.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(82,'sentence','nl','Het koele, heldere licht van de ochtend.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(83,'name','en','midday','midday','midday','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(83,'name','nl','midden op de dag','midden op de dag','midden op de dag','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(83,'sentence','en','High sun and short shadows.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(83,'sentence','nl','Een hoge zon en korte schaduwen.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(84,'name','en','Dusk','dusk','dusk','{"type": "user"}',NULL,0);
INSERT INTO "entry_texts" VALUES(84,'name','nl','avond','avond','avond','{"type": "artwall"}','en',1);
INSERT INTO "entry_texts" VALUES(84,'sentence','en','Dusk or sunset, outdoors.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(84,'sentence','nl','Schemering of zonsondergang, buiten.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(86,'name','en','oil','oil','oil','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(86,'name','nl','olieverf','olieverf','olieverf','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(86,'sentence','en','Painted in oil paint, on canvas or a panel.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(86,'sentence','nl','Geschilderd met olieverf, op doek of paneel.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(87,'name','en','watercolour','watercolour','watercolour','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(87,'name','nl','aquarel','aquarel','aquarel','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(87,'sentence','en','Painted in watercolour, thin and transparent on paper.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(87,'sentence','nl','Geschilderd met waterverf, dun en doorzichtig op papier.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(88,'name','en','gouache','gouache','gouache','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(88,'name','nl','gouache','gouache','gouache','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(88,'sentence','en','Painted in opaque watercolour on paper.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(88,'sentence','nl','Geschilderd met dekkende waterverf op papier.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(89,'name','en','tempera','tempera','tempera','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(89,'name','nl','tempera','tempera','tempera','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(89,'sentence','en','Painted in egg tempera, often on a wooden panel with gold.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(89,'sentence','nl','Geschilderd met eitempera, vaak op een houten paneel met goud.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(90,'name','en','fresco','fresco','fresco','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(90,'name','nl','fresco','fresco','fresco','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(90,'sentence','en','Painted on a wall or a ceiling in wet plaster.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(90,'sentence','nl','Op een muur of plafond geschilderd, in nat pleisterwerk.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(91,'name','en','pastel','pastel','pastel','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(91,'name','nl','pastel','pastel','pastel','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(91,'sentence','en','Drawn in soft coloured chalks.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(91,'sentence','nl','Getekend met zacht, gekleurd krijt.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(92,'name','en','drawing','drawing','drawing','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(92,'name','nl','tekening','tekening','tekening','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(92,'sentence','en','Drawn with a pencil, chalk, charcoal or a pen.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(92,'sentence','nl','Getekend met potlood, krijt, houtskool of pen.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(93,'name','en','ink','ink','ink','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(93,'name','nl','inkt','inkt','inkt','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(93,'sentence','en','Made with ink and a brush or a pen, as in Chinese and Japanese art.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(93,'sentence','nl','Gemaakt met inkt en een penseel of pen, zoals in Chinese en Japanse kunst.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(94,'name','en','etching','etching','etching','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(94,'name','nl','ets','ets','ets','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(94,'sentence','en','Printed from a metal plate with lines bitten in by acid.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(94,'sentence','nl','Gedrukt van een metalen plaat met lijnen die door zuur zijn uitgebeten.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(95,'name','en','engraving','engraving','engraving','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(95,'name','nl','gravure','gravure','gravure','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(95,'sentence','en','Printed from a metal plate with lines cut by hand.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(95,'sentence','nl','Gedrukt van een metalen plaat met lijnen die met de hand zijn gesneden.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(96,'name','en','woodblock print','woodblock print','woodblock print','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(96,'name','nl','houtsnede','houtsnede','houtsnede','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(96,'sentence','en','Printed from carved wooden blocks, such as Japanese prints.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(96,'sentence','nl','Gedrukt van gesneden houtblokken, zoals Japanse prenten.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(97,'name','en','lithograph','lithograph','lithograph','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(97,'name','nl','litho','litho','litho','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(97,'sentence','en','Printed from a flat stone or plate.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(97,'sentence','nl','Gedrukt van een vlakke steen of plaat.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(98,'name','en','screen print','screen print','screen print','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(98,'name','nl','zeefdruk','zeefdruk','zeefdruk','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(98,'sentence','en','Printed through a fine screen in flat areas of colour.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(98,'sentence','nl','Door een fijne zeef gedrukt, in egale kleurvlakken.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(99,'name','en','poster','poster','poster','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(99,'name','nl','affiche','affiche','affiche','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(99,'sentence','en','Made as a poster, to advertise or to announce.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(99,'sentence','nl','Gemaakt als affiche, om reclame te maken of iets aan te kondigen.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(100,'name','en','photograph','photograph','photograph','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(100,'name','nl','foto','foto','foto','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(100,'sentence','en','A photograph rather than a painting or a print.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(100,'sentence','nl','Een foto, geen schilderij of prent.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(101,'name','en','collage','collage','collage','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(101,'name','nl','collage','collage','collage','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(101,'sentence','en','Made of pieces of paper, cloth or other things stuck together.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(101,'sentence','nl','Gemaakt van stukken papier, stof of andere dingen die op elkaar zijn geplakt.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(102,'name','en','mosaic','mosaic','mosaic','{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(102,'name','nl','mozaïek','mozaïek','mozaiek','{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(102,'sentence','en','Made of small pieces of stone or glass.',NULL,NULL,'{"type": "artwall"}',NULL,0);
INSERT INTO "entry_texts" VALUES(102,'sentence','nl','Gemaakt van kleine stukjes steen of glas.',NULL,NULL,'{"type": "artwall"}','en',0);
INSERT INTO "entry_texts" VALUES(103,'name','en','Top 10','top 10','top 10','{"type": "user"}',NULL,0);
INSERT INTO "entry_texts" VALUES(104,'name','en','Jan Étienne','jan étienne','jan etienne','{"type": "user"}',NULL,0);
INSERT INTO "entry_texts" VALUES(105,'name','en','Anna Moon','anna moon','anna moon','{"type": "user"}',NULL,0);
INSERT INTO "entry_texts" VALUES(106,'name','en','Clouds','clouds','clouds','{"type": "user"}',NULL,0);
INSERT INTO "entry_texts" VALUES(106,'sentence','en','Any sky with clouds',NULL,NULL,'{"type": "user"}',NULL,0);
INSERT INTO "entry_texts" VALUES(107,'name','en','New name','new name','new name','{"type": "user"}',NULL,0);
INSERT INTO "entry_texts" VALUES(108,'name','en','haven','haven','haven','{"type": "user"}',NULL,0);
INSERT INTO "entry_texts" VALUES(109,'name','und','Nobody''s artist','nobody''s artist','nobody''s artist','{"type": "file"}',NULL,0);
CREATE TABLE file_names (
    one INTEGER PRIMARY KEY CHECK (one = 1),
    reading INTEGER NOT NULL
);
INSERT INTO "file_names" VALUES(1,1);
CREATE TABLE folder_marks (
    folder TEXT PRIMARY KEY,
    kind TEXT NOT NULL
);
INSERT INTO "folder_marks" VALUES('Holland','art');
CREATE TABLE former_ids (
    former_id TEXT PRIMARY KEY,
    artwork_id TEXT NOT NULL
);
CREATE TABLE kept_apart (
    -- The one with the lower ID.
    older INTEGER NOT NULL,
    younger INTEGER NOT NULL,
    PRIMARY KEY (older, younger)
) WITHOUT ROWID;
INSERT INTO "kept_apart" VALUES(46,108);
CREATE TABLE languages_only_fetched (
    language TEXT PRIMARY KEY
) WITHOUT ROWID;
INSERT INTO "languages_only_fetched" VALUES('nl');
CREATE TABLE list_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    -- Its list, or "artist".
    list_name TEXT NOT NULL,
    -- What shows of its names and sentences in entry_texts, in the shown language.
    name_key TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    curator_may_use INTEGER NOT NULL,
    from_files INTEGER NOT NULL,
    -- A user made it, or changed it, which a proposal of the Curator never undoes.
    by_user INTEGER NOT NULL,
    -- The English name of the starter entry that it is, also after a user renamed it.
    starter TEXT,
    -- It is there to choose from, also without artworks. The others are only here
    -- because an artwork, a saved search, or an earlier name still points to them, and
    -- so is every artist.
    listed INTEGER NOT NULL,
    -- The ID that Wikidata has for an artist, such as Q130531, when it is known.
    wikidata_id TEXT
);
INSERT INTO "list_entries" VALUES(1,'style','abstract','Abstract','Shapes, colours and lines that stand for themselves rather than for things in the world.',1,0,0,'Abstract',1,NULL);
INSERT INTO "list_entries" VALUES(2,'style','abstract expressionism','Abstract Expressionism','Large, gestural or colour-field paintings from New York after 1945, such as Pollock and Rothko.',1,0,0,'Abstract Expressionism',1,NULL);
INSERT INTO "list_entries" VALUES(3,'style','academic art','Academic Art','Polished, carefully finished paintings in the manner taught by the European academies of the 1800s.',1,0,0,'Academic Art',1,NULL);
INSERT INTO "list_entries" VALUES(4,'style','ancient art','Ancient Art','Art from ancient Egypt, Greece, Rome and the other early civilisations.',1,0,0,'Ancient Art',1,NULL);
INSERT INTO "list_entries" VALUES(5,'style','art deco','Art Deco','Sleek, geometric and glamorous art and design from the 1920s and 1930s.',1,0,0,'Art Deco',1,NULL);
INSERT INTO "list_entries" VALUES(6,'style','art nouveau','Art Nouveau','Flowing lines, plants and ornament from about 1890 to 1910, such as Mucha and the posters of Paris.',1,0,0,'Art Nouveau',1,NULL);
INSERT INTO "list_entries" VALUES(7,'style','arts and crafts','Arts and Crafts','Handmade design and illustration from Britain around 1860 to 1910, such as William Morris.',1,0,0,'Arts and Crafts',1,NULL);
INSERT INTO "list_entries" VALUES(8,'style','barbizon school','Barbizon School','Quiet, truthful French landscapes from about 1830 to 1870, often of the forest of Fontainebleau.',1,0,0,'Barbizon School',1,NULL);
INSERT INTO "list_entries" VALUES(9,'style','baroque','Baroque','Dramatic light, movement and rich detail from the 1600s, such as Caravaggio and Rubens.',1,0,0,'Baroque',1,NULL);
INSERT INTO "list_entries" VALUES(10,'style','bauhaus','Bauhaus','Clean, geometric art and design from the German school of the 1920s and those it taught.',1,0,0,'Bauhaus',1,NULL);
INSERT INTO "list_entries" VALUES(11,'style','byzantine','Byzantine','Solemn religious images on gold from the Eastern Roman Empire, such as icons and mosaics.',1,0,0,'Byzantine',1,NULL);
INSERT INTO "list_entries" VALUES(12,'style','chinese painting','Chinese Painting','Ink and colour on silk or paper in the Chinese tradition, often mountains, water, birds and flowers.',1,0,0,'Chinese Painting',1,NULL);
INSERT INTO "list_entries" VALUES(13,'style','contemporary art','Contemporary Art','Art made from about 1970 until today that fits none of the other styles.',1,0,0,'Contemporary Art',1,NULL);
INSERT INTO "list_entries" VALUES(15,'style','dada','Dada','Playful, absurd art that mocked art itself, from about 1916 to 1924.',1,0,0,'Dada',1,NULL);
INSERT INTO "list_entries" VALUES(16,'style','de stijl','De Stijl','Straight lines, right angles and primary colours from the Netherlands after 1917, such as Mondrian.',1,0,0,'De Stijl',1,NULL);
INSERT INTO "list_entries" VALUES(17,'style','dutch golden age','Dutch Golden Age','Paintings from the Dutch Republic in the 1600s: interiors, portraits, still lifes, seas and landscapes.',1,0,0,'Dutch Golden Age',1,NULL);
INSERT INTO "list_entries" VALUES(18,'style','early renaissance','Early Renaissance','Italian art of the 1400s that discovered perspective, such as Botticelli and Fra Angelico.',1,0,0,'Early Renaissance',1,NULL);
INSERT INTO "list_entries" VALUES(19,'style','expressionism','Expressionism','Strong colours and distorted forms that show a feeling more than how things look, mostly German, about 1905 to 1925.',1,0,0,'Expressionism',1,NULL);
INSERT INTO "list_entries" VALUES(20,'style','fauvism','Fauvism','Wild, unnatural colour laid on boldly, such as Matisse and Derain, about 1905 to 1910.',1,0,0,'Fauvism',1,NULL);
INSERT INTO "list_entries" VALUES(21,'style','folk art','Folk Art','Decorative, traditional art by makers without an academic training.',1,0,0,'Folk Art',1,NULL);
INSERT INTO "list_entries" VALUES(22,'style','futurism','Futurism','Speed, machines and movement, from Italy about 1909 to 1920.',1,0,0,'Futurism',1,NULL);
INSERT INTO "list_entries" VALUES(23,'style','gothic','Gothic','Religious art of the Middle Ages, about 1150 to 1400, with gold, slender figures and stained glass.',1,0,0,'Gothic',1,NULL);
INSERT INTO "list_entries" VALUES(24,'style','high renaissance','High Renaissance','Balanced, harmonious Italian art from about 1490 to 1530, such as Leonardo, Raphael and Michelangelo.',1,0,0,'High Renaissance',1,NULL);
INSERT INTO "list_entries" VALUES(25,'style','impressionism','Impressionism','Quick, visible brushwork, everyday scenes and changing light, mostly in France from about 1860 to 1890.',1,0,0,'Impressionism',1,NULL);
INSERT INTO "list_entries" VALUES(26,'style','mannerism','Mannerism','Elegant, stretched figures and unusual colours after the High Renaissance, about 1520 to 1600.',1,0,0,'Mannerism',1,NULL);
INSERT INTO "list_entries" VALUES(27,'style','minimalism','Minimalism','Very little: plain shapes, flat colour and repetition, from the 1960s on.',1,0,0,'Minimalism',1,NULL);
INSERT INTO "list_entries" VALUES(28,'style','modernism','Modernism','Art from about 1900 to 1970 that broke with tradition and fits none of the narrower styles.',1,0,0,'Modernism',1,NULL);
INSERT INTO "list_entries" VALUES(29,'style','naïve art','Naïve Art','Simple, direct pictures with bright colours and little perspective, such as Henri Rousseau.',1,0,0,'Naïve Art',1,NULL);
INSERT INTO "list_entries" VALUES(30,'style','natural history','Natural History','Accurate drawings and prints of plants, animals and birds, made to study them.',1,0,0,'Natural History',1,NULL);
INSERT INTO "list_entries" VALUES(31,'style','neoclassicism','Neoclassicism','Calm, clear art modelled on ancient Greece and Rome, from about 1760 to 1830.',1,0,0,'Neoclassicism',1,NULL);
INSERT INTO "list_entries" VALUES(32,'style','neo-impressionism','Neo-Impressionism','Small dots or strokes of pure colour side by side, such as Seurat and Signac.',1,0,0,'Neo-Impressionism',1,NULL);
INSERT INTO "list_entries" VALUES(33,'style','northern renaissance','Northern Renaissance','Detailed art from the Low Countries and Germany in the 1400s and 1500s, such as Van Eyck and Dürer.',1,0,0,'Northern Renaissance',1,NULL);
INSERT INTO "list_entries" VALUES(34,'style','pop art','Pop Art','Images from advertising, comics and everyday things, from the 1950s and 1960s.',1,0,0,'Pop Art',1,NULL);
INSERT INTO "list_entries" VALUES(35,'style','post-impressionism','Post-Impressionism','After Impressionism: strong colour, firm outlines and personal expression, such as Van Gogh, Cézanne and Gauguin.',1,0,0,'Post-Impressionism',1,NULL);
INSERT INTO "list_entries" VALUES(36,'style','pre-raphaelite','Pre-Raphaelite','Bright, detailed British paintings of legends and poems, from about 1848 to 1900.',1,0,0,'Pre-Raphaelite',1,NULL);
INSERT INTO "list_entries" VALUES(37,'style','realism','Realism','Ordinary people and places shown as they are, without making them prettier, mostly 1840 to 1880.',1,0,0,'Realism',1,NULL);
INSERT INTO "list_entries" VALUES(38,'style','rococo','Rococo','Light, playful and ornate art of the 1700s, with soft colours, gardens and parties.',1,0,0,'Rococo',1,NULL);
INSERT INTO "list_entries" VALUES(39,'style','romanticism','Romanticism','Strong feeling and the power of nature, from about 1790 to 1850, such as Turner and Friedrich.',1,0,0,'Romanticism',1,NULL);
INSERT INTO "list_entries" VALUES(40,'style','shin-hanga','Shin-hanga','Japanese woodblock prints from about 1915 to 1960 that renewed ukiyo-e with Western light, such as Hasui.',1,0,0,'Shin-hanga',1,NULL);
INSERT INTO "list_entries" VALUES(41,'style','surrealism','Surrealism','Dreamlike, impossible scenes from the 1920s on, such as Dalí and Magritte.',1,0,0,'Surrealism',1,NULL);
INSERT INTO "list_entries" VALUES(42,'style','symbolism','Symbolism','Mysterious images of ideas, dreams and moods, from about 1880 to 1910.',1,0,0,'Symbolism',1,NULL);
INSERT INTO "list_entries" VALUES(43,'style','ukiyo-e','Ukiyo-e','Japanese woodblock prints and paintings of the Edo period, about 1600 to 1868.',1,0,0,'Ukiyo-e',1,NULL);
INSERT INTO "list_entries" VALUES(44,'tag','landscape','landscape','Open country, fields, hills or valleys are the main subject.',1,0,0,'landscape',1,NULL);
INSERT INTO "list_entries" VALUES(45,'tag','seascape','seascape','The sea or the coast is the main subject.',1,0,0,'seascape',1,NULL);
INSERT INTO "list_entries" VALUES(46,'tag','harbour','harbour','Ships at a quay, a port or a harbour town.',1,0,0,'harbour',1,NULL);
INSERT INTO "list_entries" VALUES(47,'tag','river','river','A river, a canal or a stream plays a large part.',1,0,0,'river',1,NULL);
INSERT INTO "list_entries" VALUES(48,'tag','lake','lake','A lake or a pond plays a large part.',1,0,0,'lake',1,NULL);
INSERT INTO "list_entries" VALUES(49,'tag','mountains','mountains','Mountains or high hills fill much of the picture.',1,0,0,'mountains',1,NULL);
INSERT INTO "list_entries" VALUES(50,'tag','forest','forest','Woods, trees or the inside of a forest.',1,0,0,'forest',1,NULL);
INSERT INTO "list_entries" VALUES(51,'tag','garden','garden','A garden or a park, planted by people.',1,0,0,'garden',1,NULL);
INSERT INTO "list_entries" VALUES(52,'tag','flowers','flowers','Flowers are the subject, in a vase, a field or a garden.',1,0,0,'flowers',1,NULL);
INSERT INTO "list_entries" VALUES(53,'tag','still life','still life','Things on a table or a shelf, such as fruit, flowers, vessels or books.',1,0,0,'still life',1,NULL);
INSERT INTO "list_entries" VALUES(54,'tag','food and drink','food and drink','Meals, markets, fruit, wine or people eating and drinking.',1,0,0,'food and drink',1,NULL);
INSERT INTO "list_entries" VALUES(55,'tag','portrait','portrait','One or a few people shown to be recognised, mostly by their face.',1,0,0,'portrait',1,NULL);
INSERT INTO "list_entries" VALUES(56,'tag','self-portrait','self-portrait','The artist shows themself.',1,0,0,'self-portrait',1,NULL);
INSERT INTO "list_entries" VALUES(57,'tag','figures','figures','People are the main subject, but not as a portrait.',1,0,0,'figures',1,NULL);
INSERT INTO "list_entries" VALUES(58,'tag','nude','nude','A person without clothes is the subject.',1,0,0,'nude',1,NULL);
INSERT INTO "list_entries" VALUES(59,'tag','children','children','Children play an important part.',1,0,0,'children',1,NULL);
INSERT INTO "list_entries" VALUES(60,'tag','people at work','people at work','People working, such as farmers, fishermen, craftsmen or servants.',1,0,0,'people at work',1,NULL);
INSERT INTO "list_entries" VALUES(61,'tag','animals','animals','Animals are the main subject, wild or tame.',1,0,0,'animals',1,NULL);
INSERT INTO "list_entries" VALUES(62,'tag','birds','birds','One or more birds are the main subject.',1,0,0,'birds',1,NULL);
INSERT INTO "list_entries" VALUES(63,'tag','horses','horses','Horses play an important part.',1,0,0,'horses',1,NULL);
INSERT INTO "list_entries" VALUES(64,'tag','dogs','dogs','Dogs play an important part.',1,0,0,'dogs',1,NULL);
INSERT INTO "list_entries" VALUES(65,'tag','cats','cats','Cats play an important part.',1,0,0,'cats',1,NULL);
INSERT INTO "list_entries" VALUES(66,'tag','city','city','Streets, squares, rooftops or the skyline of a town or city.',1,0,0,'city',1,NULL);
INSERT INTO "list_entries" VALUES(67,'tag','street scene','street scene','Everyday life on a street, with people passing by.',1,0,0,'street scene',1,NULL);
INSERT INTO "list_entries" VALUES(68,'tag','architecture','architecture','Buildings are the main subject, inside or out.',1,0,0,'architecture',1,NULL);
INSERT INTO "list_entries" VALUES(69,'tag','interior','interior','The inside of a room or a house.',1,0,0,'interior',1,NULL);
INSERT INTO "list_entries" VALUES(70,'tag','village','village','A village or small houses in the country.',1,0,0,'village',1,NULL);
INSERT INTO "list_entries" VALUES(71,'tag','boats','boats','Boats or ships are an important part of the picture.',1,0,0,'boats',1,NULL);
INSERT INTO "list_entries" VALUES(72,'tag','religious scene','religious scene','A story or a figure from a religion, such as the Bible or the lives of saints.',1,0,0,'religious scene',1,NULL);
INSERT INTO "list_entries" VALUES(73,'tag','mythology','mythology','Gods, heroes or legends, such as those of Greece and Rome.',1,0,0,'mythology',1,NULL);
INSERT INTO "list_entries" VALUES(74,'tag','historical scene','historical scene','An event from history, such as a battle or a coronation.',1,0,0,'historical scene',1,NULL);
INSERT INTO "list_entries" VALUES(75,'tag','music and dance','music and dance','People making music, dancing or watching a performance.',1,0,0,'music and dance',1,NULL);
INSERT INTO "list_entries" VALUES(76,'tag','spring','spring','Blossom, fresh green and the first warm days.',1,0,0,'spring',1,NULL);
INSERT INTO "list_entries" VALUES(77,'tag','summer','summer','Full leaves, ripe fields and strong sunlight.',1,0,0,'summer',1,NULL);
INSERT INTO "list_entries" VALUES(78,'tag','autumn','autumn','Coloured leaves, harvests and the end of the year.',1,0,0,'autumn',1,NULL);
INSERT INTO "list_entries" VALUES(79,'tag','winter','winter','Bare trees, cold and short days.',1,0,0,'winter',1,NULL);
INSERT INTO "list_entries" VALUES(81,'tag','dawn','dawn','Sunrise or the first light of the day.',1,0,0,'dawn',1,NULL);
INSERT INTO "list_entries" VALUES(82,'tag','morning','morning','The cool, clear light of the morning.',1,0,0,'morning',1,NULL);
INSERT INTO "list_entries" VALUES(83,'tag','midday','midday','High sun and short shadows.',1,0,0,'midday',1,NULL);
INSERT INTO "list_entries" VALUES(84,'tag','dusk','Dusk','Dusk or sunset, outdoors.',1,0,1,'evening',1,NULL);
INSERT INTO "list_entries" VALUES(86,'tag','oil','oil','Painted in oil paint, on canvas or a panel.',1,0,0,'oil',1,NULL);
INSERT INTO "list_entries" VALUES(87,'tag','watercolour','watercolour','Painted in watercolour, thin and transparent on paper.',1,0,0,'watercolour',1,NULL);
INSERT INTO "list_entries" VALUES(88,'tag','gouache','gouache','Painted in opaque watercolour on paper.',1,0,0,'gouache',1,NULL);
INSERT INTO "list_entries" VALUES(89,'tag','tempera','tempera','Painted in egg tempera, often on a wooden panel with gold.',1,0,0,'tempera',1,NULL);
INSERT INTO "list_entries" VALUES(90,'tag','fresco','fresco','Painted on a wall or a ceiling in wet plaster.',1,0,0,'fresco',1,NULL);
INSERT INTO "list_entries" VALUES(91,'tag','pastel','pastel','Drawn in soft coloured chalks.',1,0,0,'pastel',1,NULL);
INSERT INTO "list_entries" VALUES(92,'tag','drawing','drawing','Drawn with a pencil, chalk, charcoal or a pen.',1,0,0,'drawing',1,NULL);
INSERT INTO "list_entries" VALUES(93,'tag','ink','ink','Made with ink and a brush or a pen, as in Chinese and Japanese art.',1,0,0,'ink',1,NULL);
INSERT INTO "list_entries" VALUES(94,'tag','etching','etching','Printed from a metal plate with lines bitten in by acid.',1,0,0,'etching',1,NULL);
INSERT INTO "list_entries" VALUES(95,'tag','engraving','engraving','Printed from a metal plate with lines cut by hand.',1,0,0,'engraving',1,NULL);
INSERT INTO "list_entries" VALUES(96,'tag','woodblock print','woodblock print','Printed from carved wooden blocks, such as Japanese prints.',1,0,0,'woodblock print',1,NULL);
INSERT INTO "list_entries" VALUES(97,'tag','lithograph','lithograph','Printed from a flat stone or plate.',1,0,0,'lithograph',1,NULL);
INSERT INTO "list_entries" VALUES(98,'tag','screen print','screen print','Printed through a fine screen in flat areas of colour.',1,0,0,'screen print',1,NULL);
INSERT INTO "list_entries" VALUES(99,'tag','poster','poster','Made as a poster, to advertise or to announce.',1,0,0,'poster',1,NULL);
INSERT INTO "list_entries" VALUES(100,'tag','photograph','photograph','A photograph rather than a painting or a print.',1,0,0,'photograph',1,NULL);
INSERT INTO "list_entries" VALUES(101,'tag','collage','collage','Made of pieces of paper, cloth or other things stuck together.',1,0,0,'collage',1,NULL);
INSERT INTO "list_entries" VALUES(102,'tag','mosaic','mosaic','Made of small pieces of stone or glass.',1,0,0,'mosaic',1,NULL);
INSERT INTO "list_entries" VALUES(103,'collection','top 10','Top 10','',1,0,1,NULL,1,NULL);
INSERT INTO "list_entries" VALUES(104,'artist','jan étienne','Jan Étienne','',0,0,0,NULL,0,NULL);
INSERT INTO "list_entries" VALUES(105,'artist','anna moon','Anna Moon','',0,0,0,NULL,0,NULL);
INSERT INTO "list_entries" VALUES(106,'tag','clouds','Clouds','Any sky with clouds',1,0,1,NULL,1,NULL);
INSERT INTO "list_entries" VALUES(107,'collection','new name','New name','',1,0,1,NULL,1,NULL);
INSERT INTO "list_entries" VALUES(108,'tag','haven','haven','',1,0,1,'harbour',1,NULL);
INSERT INTO "list_entries" VALUES(109,'artist','nobody''s artist','Nobody''s artist','',0,0,0,NULL,0,NULL);
CREATE TABLE list_proposal (
    one INTEGER PRIMARY KEY CHECK (one = 1),
    proposal TEXT,
    confirmed INTEGER NOT NULL
);
CREATE TABLE list_suggestion_texts (
    list_name TEXT NOT NULL,
    name_key TEXT NOT NULL,
    language TEXT NOT NULL,
    -- NULL is a text that is not translated.
    name TEXT,
    -- The key of that name, by which it is known too.
    shown_key TEXT,
    description TEXT,
    reason TEXT,
    PRIMARY KEY (list_name, name_key, language)
) WITHOUT ROWID;
INSERT INTO "list_suggestion_texts" VALUES('tag','golven','en','Swell','swell',NULL,NULL);
CREATE TABLE list_suggestion_works (
    list_name TEXT NOT NULL,
    name_key TEXT NOT NULL,
    artwork_id TEXT NOT NULL,
    PRIMARY KEY (list_name, name_key, artwork_id)
);
INSERT INTO "list_suggestion_works" VALUES('tag','golven','sha256:4219dae5055f508173a48a7d3457fc4c574d623e9e8e2e54d8f7f8ea7052fd13');
INSERT INTO "list_suggestion_works" VALUES('tag','waves','sha256:4219dae5055f508173a48a7d3457fc4c574d623e9e8e2e54d8f7f8ea7052fd13');
CREATE TABLE list_suggestions (
    list_name TEXT NOT NULL,
    name_key TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    reason TEXT NOT NULL,
    starter INTEGER NOT NULL,
    dismissed INTEGER NOT NULL,
    -- That of the name and the description, and that of the reason.
    language TEXT NOT NULL DEFAULT 'en',
    reason_language TEXT NOT NULL DEFAULT 'en',
    PRIMARY KEY (list_name, name_key)
);
INSERT INTO "list_suggestions" VALUES('tag','golven','Golven','De golven van de zee en het strand, als het hard waait.','',0,0,'nl','en');
INSERT INTO "list_suggestions" VALUES('tag','waves','Waves','The sea in motion, when there is a lot of wind.','',0,0,'en','en');
CREATE TABLE missing_artworks (
    -- What artwork_entries knows it by, which is short and stays when its file changes or
    -- goes missing. No missing one has the number of another artwork.
    number INTEGER PRIMARY KEY,
    id TEXT NOT NULL UNIQUE,
    sha256 TEXT NOT NULL,
    relative_path TEXT NOT NULL,
    year INTEGER,
    favorite INTEGER NOT NULL,
    width INTEGER,
    height INTEGER,
    orientation INTEGER,
    format TEXT,
    file_size INTEGER NOT NULL,
    modified_at REAL NOT NULL,
    catalog_order INTEGER NOT NULL DEFAULT 0,
    period TEXT NOT NULL,
    -- Its titles in every language, to search in, each on a line. The names of its artist
    -- are in entry_texts.
    search_text TEXT NOT NULL,
    -- The names and folders of all its files, to search in too.
    search_paths TEXT NOT NULL DEFAULT '',
    -- The entries of its artist and its style. Its tags and collections are in
    -- artwork_entries.
    artist_id INTEGER,
    style_id INTEGER,
    -- What it is: what its folder gives it, or what a user chose.
    kind TEXT NOT NULL,
    curation_status TEXT NOT NULL,
    -- Its details come from a match that no picture confirmed.
    match_not_confirmed INTEGER NOT NULL DEFAULT 0,
    -- Last, because filters and the wall do not read what is below.
    folder_kind TEXT NOT NULL,
    -- Those of its artist, year, style, and kind, as a JSON object. Those of its texts
    -- are with them.
    origins TEXT NOT NULL,
    -- What Artwall tells below the Curator's notes, as a JSON list of codes. A reason of
    -- the Curator in them is an object with its words by language.
    artwalls_notes TEXT NOT NULL DEFAULT '[]',
    -- What the Curator's latest task on it did, as a JSON list of codes, or of
    -- sentences from before those.
    curator_steps TEXT NOT NULL DEFAULT '[]',
    -- The results that the Curator considered without a match, as a JSON list. Why each
    -- is another work is an object with the words by language.
    curator_candidates TEXT NOT NULL DEFAULT '[]',
    -- The files whose names told the title, the artist, or the year, as a JSON object.
    names_read TEXT NOT NULL DEFAULT '{}'
);
INSERT INTO "missing_artworks" VALUES(4,'sha256:5b6cd3377fefbb40884ae4e5957e53bdff835a38e86c405a2f705f43590705e0','5b6cd3377fefbb40884ae4e5957e53bdff835a38e86c405a2f705f43590705e0','Lent out/Moon.png',NULL,1,4,4,NULL,'PNG',76,1798534100.5850151,0,'no-year','moon','',105,NULL,'other','checked-by-you',0,'other','{"fields": {"artist": {"type": "user"}}}','[]','[]','[]','{"title": "Lent out/Moon.png"}');
CREATE TABLE names_asked (
    work INTEGER NOT NULL,
    link TEXT NOT NULL,
    language TEXT NOT NULL,
    PRIMARY KEY (work, link, language)
) WITHOUT ROWID;
INSERT INTO "names_asked" VALUES(2,'https://www.wikidata.org/wiki/Q1','nl');
CREATE TABLE names_to_translate (
    language TEXT NOT NULL,
    -- "entry", or "suggestion" or "proposal" for what the Curator proposes.
    source TEXT NOT NULL,
    list_name TEXT NOT NULL,
    -- That of an entry, or 0 for what is only proposed.
    entry_id INTEGER NOT NULL,
    -- That of the first name of what is proposed, or nothing for an entry.
    name_key TEXT NOT NULL,
    -- As in translation_queue, among what a user chose.
    added INTEGER NOT NULL,
    -- After the last one it waits no more.
    tries INTEGER NOT NULL DEFAULT 0,
    -- Those that are done and those that failed stay until the order ends: it counts
    -- them, and no work of it asks for a name again that failed.
    is_done INTEGER NOT NULL DEFAULT 0,
    busy INTEGER NOT NULL DEFAULT 0,
    -- As in translation_queue.
    put_off INTEGER NOT NULL DEFAULT 0,
    has_gained INTEGER NOT NULL DEFAULT 0,
    -- As in translation_queue: "name" and "sentence".
    again TEXT,
    PRIMARY KEY (language, source, list_name, entry_id, name_key)
) WITHOUT ROWID;
INSERT INTO "names_to_translate" VALUES('nl','suggestion','tag',0,'waves',1,0,0,0,0,0,NULL);
CREATE TABLE names_unanswered (
    work INTEGER NOT NULL,
    language TEXT NOT NULL,
    source TEXT NOT NULL,
    -- It is asked again, so nobody is told, and only stopping that brings it back.
    asked_again INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (work, language)
) WITHOUT ROWID;
INSERT INTO "names_unanswered" VALUES(2,'nl','Wikidata',0);
CREATE TABLE saved_searches (
    name TEXT PRIMARY KEY,
    text_query TEXT NOT NULL DEFAULT '',
    folders TEXT NOT NULL DEFAULT '[]',
    collections TEXT NOT NULL DEFAULT '[]',
    artists TEXT NOT NULL DEFAULT '[]',
    years TEXT NOT NULL DEFAULT '[]',
    tags TEXT NOT NULL DEFAULT '[]',
    styles TEXT NOT NULL DEFAULT '[]',
    kinds TEXT NOT NULL DEFAULT '[]',
    statuses TEXT NOT NULL DEFAULT '[]'
);
INSERT INTO "saved_searches" VALUES('By the sea','','["Holland"]','[]','[]','[]','[71]','[]','[]','[]');
INSERT INTO "saved_searches" VALUES('By some','','[]','[]','[104, 109, null]','[]','[]','[]','[]','[]');
CREATE TABLE shown_language (
    one INTEGER PRIMARY KEY CHECK (one = 1),
    language TEXT NOT NULL,
    -- It was another one once, when there were works already that an order for
    -- translations takes. Only then are translations offered.
    switched INTEGER NOT NULL DEFAULT 0
);
INSERT INTO "shown_language" VALUES(1,'en',0);
CREATE TABLE translation_orders (
    language TEXT PRIMARY KEY,
    -- When it was asked for: the lowest goes first.
    added INTEGER NOT NULL,
    -- How many works it is about, also those that are done.
    works INTEGER NOT NULL,
    -- The Curator translates what the sources do not have. Without a model, an order
    -- only asks the sources.
    by_curator INTEGER NOT NULL DEFAULT 0,
    -- How many artists, styles, tags, collections, and suggestions it is about.
    names INTEGER NOT NULL DEFAULT 0,
    -- When it was asked for, in seconds since 1970, or NULL when nobody knows.
    started REAL
);
INSERT INTO "translation_orders" VALUES('nl',1,2,1,1,1790000000.0);
CREATE TABLE translation_queue (
    work INTEGER NOT NULL,
    language TEXT NOT NULL,
    -- As in curator_queue: 0 for a work for which a user asked on its page, 1 for works
    -- that a user chose, and 2 for the rest.
    place INTEGER NOT NULL,
    -- When they were added within their place, counted together with those of
    -- curator_queue.
    added INTEGER NOT NULL,
    -- How often its step failed.
    tries INTEGER NOT NULL DEFAULT 0,
    -- What is done next for it: what is asked first of the sources, which puts works
    -- together that are asked for together, 10 when it waits for the Curator, or 20
    -- when it waits for nothing more and stays until its order ends, which counts it.
    -- What it still lacks is looked up when it has its turn.
    step INTEGER NOT NULL,
    -- The Curator translates what the sources do not have.
    by_curator INTEGER NOT NULL DEFAULT 0,
    -- It belongs to the order for its language, which counts it.
    in_order INTEGER NOT NULL DEFAULT 0,
    -- The Curator is translating it now. Nothing is busy after a restart.
    busy INTEGER NOT NULL DEFAULT 0,
    -- How often the model did not answer about it. The others go first then, or one
    -- work that a model always breaks on would hold up all of them.
    put_off INTEGER NOT NULL DEFAULT 0,
    -- It got a text or a name from this order.
    has_gained INTEGER NOT NULL DEFAULT 0,
    -- What the order still has to make again although it is there, as a JSON list of
    -- "title", "description", "notes", and "reasons", or NULL when it only adds what is
    -- missing.
    again TEXT,
    PRIMARY KEY (work, language)
) WITHOUT ROWID;
INSERT INTO "translation_queue" VALUES(2,'nl',1,1,0,0,1,1,0,0,0,'["notes"]');
CREATE TABLE untranslated_names (
    language TEXT NOT NULL,
    source TEXT NOT NULL,
    list_name TEXT NOT NULL,
    entry_id INTEGER NOT NULL,
    name_key TEXT NOT NULL,
    PRIMARY KEY (language, source, list_name, entry_id, name_key)
) WITHOUT ROWID;
INSERT INTO "untranslated_names" VALUES('nl','suggestion','tag',0,'golven');
CREATE TABLE untranslated_works (
    work INTEGER NOT NULL,
    language TEXT NOT NULL,
    PRIMARY KEY (work, language)
) WITHOUT ROWID;
INSERT INTO "untranslated_works" VALUES(2,'nl');
CREATE INDEX artworks_sha256
    ON artworks (sha256);
CREATE INDEX artworks_favorite
    ON artworks (favorite);
CREATE INDEX artworks_catalog_order
    ON artworks (catalog_order, id);
CREATE INDEX artworks_artist
    ON artworks (artist_id);
CREATE INDEX artworks_search
    ON artworks (catalog_order, artist_id, search_text, search_paths);
CREATE INDEX artwork_files_path
    ON artwork_files (missing, relative_path);
CREATE UNIQUE INDEX artwork_entries_entry
    ON artwork_entries (entry_id, taken_off, work);
CREATE INDEX former_ids_artwork_id
    ON former_ids (artwork_id);
CREATE INDEX entry_texts_name
    ON entry_texts (name_key);
CREATE INDEX curator_queue_order
    ON curator_queue (busy, place, added);
CREATE INDEX translation_queue_order
    ON translation_queue (place, language, tries, step, work);
CREATE INDEX translation_queue_curator
    ON translation_queue (step, busy, place, added, put_off);
DELETE FROM "sqlite_sequence";
INSERT INTO "sqlite_sequence" VALUES('list_entries',109);
COMMIT;
PRAGMA application_id = 29;
PRAGMA user_version = 22;
