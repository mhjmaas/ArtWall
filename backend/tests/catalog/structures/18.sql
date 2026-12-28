BEGIN TRANSACTION;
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
INSERT INTO "artwork_files" VALUES('sha256:5b6cd3377fefbb40884ae4e5957e53bdff835a38e86c405a2f705f43590705e0','Lent out/Moon.png','5b6cd3377fefbb40884ae4e5957e53bdff835a38e86c405a2f705f43590705e0',76,1798433611.2829359,1,NULL,0);
INSERT INTO "artwork_files" VALUES('sha256:af98f20fa4f5c2337dcd41f27f10c178b866dac634b3cd89824a8f6dc46adfbe','Lent out/Sky.png','af98f20fa4f5c2337dcd41f27f10c178b866dac634b3cd89824a8f6dc46adfbe',76,1798433611.2827847,1,NULL,0);
CREATE TABLE artworks (
    -- What artwork_entries knows it by, which is short and stays when its file changes or
    -- goes missing. No missing one has the number of another artwork.
    number INTEGER PRIMARY KEY,
    id TEXT NOT NULL UNIQUE,
    sha256 TEXT NOT NULL,
    relative_path TEXT NOT NULL,
    title TEXT NOT NULL,
    artist TEXT,
    year INTEGER,
    favorite INTEGER NOT NULL,
    width INTEGER,
    height INTEGER,
    orientation INTEGER,
    format TEXT,
    file_size INTEGER NOT NULL,
    modified_at REAL NOT NULL,
    catalog_order INTEGER NOT NULL DEFAULT 0,
    artist_key TEXT NOT NULL,
    period TEXT NOT NULL,
    search_text TEXT NOT NULL,
    -- The names and folders of all its files, to search in too.
    search_paths TEXT NOT NULL DEFAULT '',
    -- The entry of its style. Its tags and collections are in artwork_entries.
    style_id INTEGER,
    -- What it is: what its folder gives it, or what a user chose.
    kind TEXT NOT NULL,
    curation_status TEXT NOT NULL,
    -- Its details come from a match that no picture confirmed.
    match_not_confirmed INTEGER NOT NULL DEFAULT 0,
    -- Last, because filters and the wall do not read what is below.
    folder_kind TEXT NOT NULL,
    -- Those of its fields, as a JSON object.
    origins TEXT NOT NULL,
    curators_notes TEXT,
    -- What Artwall tells below them, as a JSON list of codes.
    artwalls_notes TEXT NOT NULL DEFAULT '[]',
    -- What the Curator's latest task on it did, as a JSON list of codes, or of
    -- sentences from before those.
    curator_steps TEXT NOT NULL DEFAULT '[]',
    -- The results that the Curator considered without a match, as a JSON list.
    curator_candidates TEXT NOT NULL DEFAULT '[]',
    -- The title is only the name of a file, for want of a better one.
    title_from_name INTEGER NOT NULL DEFAULT 0,
    -- The files whose names told the title, the artist, or the year, as a JSON object.
    names_read TEXT NOT NULL DEFAULT '{}',
    description TEXT,
    UNIQUE (relative_path)
);
INSERT INTO "artworks" VALUES(1,'sha256:af98f20fa4f5c2337dcd41f27f10c178b866dac634b3cd89824a8f6dc46adfbe','af98f20fa4f5c2337dcd41f27f10c178b866dac634b3cd89824a8f6dc46adfbe','Sky.png','Sky',NULL,NULL,1,4,4,NULL,'PNG',76,1798409477.5074101,0,'','no-year','sky
','sky.png',NULL,'other','checked-by-you',0,'other','{}',NULL,'[]','[]','[]',1,'{"title": "Sky.png"}',NULL);
INSERT INTO "artworks" VALUES(2,'sha256:eae83205a4258b5d1087c47606acd51be533eb627a38b28f55496e37f3f30231','eae83205a4258b5d1087c47606acd51be533eb627a38b28f55496e37f3f30231','Holland/Sea.png','Zeegezicht','Jan Étienne',1887,0,4,3,NULL,'PNG',76,1798409477.5072637,1,'jan étienne','1880-1889','zeegezicht
jan etienne','holland/sea.png',NULL,'art','checked-by-you',0,'art','{"fields": {"title": {"type": "user"}, "artist": {"type": "user"}, "year": {"type": "user"}, "description": {"type": "user"}}}',NULL,'[]','[]','[]',1,'{"title": "Holland/Sea.png"}','Ships that leave.');
INSERT INTO "artworks" VALUES(3,'sha256:4219dae5055f508173a48a7d3457fc4c574d623e9e8e2e54d8f7f8ea7052fd13','4219dae5055f508173a48a7d3457fc4c574d623e9e8e2e54d8f7f8ea7052fd13','Holland/Trees.png','Trees',NULL,NULL,0,3,4,NULL,'PNG',76,1798409477.5073376,2,'','no-year','trees
','holland/trees.png',NULL,'art','waiting',1,'art','{}','Found it.','[{"code": "file-calls-it-otherwise", "values": {"own": "Trees", "other": "Bomen"}}, {"code": "match-without-picture", "values": {"source": "Wikidata"}}, {"code": "no-style-fits", "values": {"why": "It is a photo."}}, {"code": "gave-up-after-time", "values": {}}]','[{"code": "details-read", "values": {"title": "Trees"}}]','[]',1,'{"title": "Holland/Trees.png"}',NULL);
CREATE TABLE catalog_commit (
    committed_at REAL NOT NULL,
    count INTEGER NOT NULL
);
INSERT INTO "catalog_commit" VALUES(1798433611.40275,3);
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
    earlier TEXT NOT NULL DEFAULT 'not-curated'
);
INSERT INTO "curator_queue" VALUES('sha256:4219dae5055f508173a48a7d3457fc4c574d623e9e8e2e54d8f7f8ea7052fd13',0,1,0,0,NULL,'curated');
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
INSERT INTO "earlier_names" VALUES('tag','night',84);
INSERT INTO "earlier_names" VALUES('tag','snow',NULL);
INSERT INTO "earlier_names" VALUES('collection','old name',105);
INSERT INTO "earlier_names" VALUES('style','cubism',NULL);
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
CREATE TABLE list_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    list_name TEXT NOT NULL,
    name_key TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    curator_may_use INTEGER NOT NULL,
    from_files INTEGER NOT NULL,
    -- A user made it, or changed it, which a proposal of the Curator never undoes.
    by_user INTEGER NOT NULL,
    -- The name of the starter entry that it is, also after a user renamed it.
    starter TEXT,
    -- It is there to choose from, also without artworks. The others are only here
    -- because an artwork, a saved search, or an earlier name still points to them.
    listed INTEGER NOT NULL,
    UNIQUE (list_name, name_key)
);
INSERT INTO "list_entries" VALUES(1,'style','abstract','Abstract','Shapes, colours and lines that stand for themselves rather than for things in the world.',1,0,0,'Abstract',1);
INSERT INTO "list_entries" VALUES(2,'style','abstract expressionism','Abstract Expressionism','Large, gestural or colour-field paintings from New York after 1945, such as Pollock and Rothko.',1,0,0,'Abstract Expressionism',1);
INSERT INTO "list_entries" VALUES(3,'style','academic art','Academic Art','Polished, carefully finished paintings in the manner taught by the European academies of the 1800s.',1,0,0,'Academic Art',1);
INSERT INTO "list_entries" VALUES(4,'style','ancient art','Ancient Art','Art from ancient Egypt, Greece, Rome and the other early civilisations.',1,0,0,'Ancient Art',1);
INSERT INTO "list_entries" VALUES(5,'style','art deco','Art Deco','Sleek, geometric and glamorous art and design from the 1920s and 1930s.',1,0,0,'Art Deco',1);
INSERT INTO "list_entries" VALUES(6,'style','art nouveau','Art Nouveau','Flowing lines, plants and ornament from about 1890 to 1910, such as Mucha and the posters of Paris.',1,0,0,'Art Nouveau',1);
INSERT INTO "list_entries" VALUES(7,'style','arts and crafts','Arts and Crafts','Handmade design and illustration from Britain around 1860 to 1910, such as William Morris.',1,0,0,'Arts and Crafts',1);
INSERT INTO "list_entries" VALUES(8,'style','barbizon school','Barbizon School','Quiet, truthful French landscapes from about 1830 to 1870, often of the forest of Fontainebleau.',1,0,0,'Barbizon School',1);
INSERT INTO "list_entries" VALUES(9,'style','baroque','Baroque','Dramatic light, movement and rich detail from the 1600s, such as Caravaggio and Rubens.',1,0,0,'Baroque',1);
INSERT INTO "list_entries" VALUES(10,'style','bauhaus','Bauhaus','Clean, geometric art and design from the German school of the 1920s and those it taught.',1,0,0,'Bauhaus',1);
INSERT INTO "list_entries" VALUES(11,'style','byzantine','Byzantine','Solemn religious images on gold from the Eastern Roman Empire, such as icons and mosaics.',1,0,0,'Byzantine',1);
INSERT INTO "list_entries" VALUES(12,'style','chinese painting','Chinese Painting','Ink and colour on silk or paper in the Chinese tradition, often mountains, water, birds and flowers.',1,0,0,'Chinese Painting',1);
INSERT INTO "list_entries" VALUES(13,'style','contemporary art','Contemporary Art','Art made from about 1970 until today that fits none of the other styles.',1,0,0,'Contemporary Art',1);
INSERT INTO "list_entries" VALUES(15,'style','dada','Dada','Playful, absurd art that mocked art itself, from about 1916 to 1924.',1,0,0,'Dada',1);
INSERT INTO "list_entries" VALUES(16,'style','de stijl','De Stijl','Straight lines, right angles and primary colours from the Netherlands after 1917, such as Mondrian.',1,0,0,'De Stijl',1);
INSERT INTO "list_entries" VALUES(17,'style','dutch golden age','Dutch Golden Age','Paintings from the Dutch Republic in the 1600s: interiors, portraits, still lifes, seas and landscapes.',1,0,0,'Dutch Golden Age',1);
INSERT INTO "list_entries" VALUES(18,'style','early renaissance','Early Renaissance','Italian art of the 1400s that discovered perspective, such as Botticelli and Fra Angelico.',1,0,0,'Early Renaissance',1);
INSERT INTO "list_entries" VALUES(19,'style','expressionism','Expressionism','Strong colours and distorted forms that show a feeling more than how things look, mostly German, about 1905 to 1925.',1,0,0,'Expressionism',1);
INSERT INTO "list_entries" VALUES(20,'style','fauvism','Fauvism','Wild, unnatural colour laid on boldly, such as Matisse and Derain, about 1905 to 1910.',1,0,0,'Fauvism',1);
INSERT INTO "list_entries" VALUES(21,'style','folk art','Folk Art','Decorative, traditional art by makers without an academic training.',1,0,0,'Folk Art',1);
INSERT INTO "list_entries" VALUES(22,'style','futurism','Futurism','Speed, machines and movement, from Italy about 1909 to 1920.',1,0,0,'Futurism',1);
INSERT INTO "list_entries" VALUES(23,'style','gothic','Gothic','Religious art of the Middle Ages, about 1150 to 1400, with gold, slender figures and stained glass.',1,0,0,'Gothic',1);
INSERT INTO "list_entries" VALUES(24,'style','high renaissance','High Renaissance','Balanced, harmonious Italian art from about 1490 to 1530, such as Leonardo, Raphael and Michelangelo.',1,0,0,'High Renaissance',1);
INSERT INTO "list_entries" VALUES(25,'style','impressionism','Impressionism','Quick, visible brushwork, everyday scenes and changing light, mostly in France from about 1860 to 1890.',1,0,0,'Impressionism',1);
INSERT INTO "list_entries" VALUES(26,'style','mannerism','Mannerism','Elegant, stretched figures and unusual colours after the High Renaissance, about 1520 to 1600.',1,0,0,'Mannerism',1);
INSERT INTO "list_entries" VALUES(27,'style','minimalism','Minimalism','Very little: plain shapes, flat colour and repetition, from the 1960s on.',1,0,0,'Minimalism',1);
INSERT INTO "list_entries" VALUES(28,'style','modernism','Modernism','Art from about 1900 to 1970 that broke with tradition and fits none of the narrower styles.',1,0,0,'Modernism',1);
INSERT INTO "list_entries" VALUES(29,'style','naïve art','Naïve Art','Simple, direct pictures with bright colours and little perspective, such as Henri Rousseau.',1,0,0,'Naïve Art',1);
INSERT INTO "list_entries" VALUES(30,'style','natural history','Natural History','Accurate drawings and prints of plants, animals and birds, made to study them.',1,0,0,'Natural History',1);
INSERT INTO "list_entries" VALUES(31,'style','neoclassicism','Neoclassicism','Calm, clear art modelled on ancient Greece and Rome, from about 1760 to 1830.',1,0,0,'Neoclassicism',1);
INSERT INTO "list_entries" VALUES(32,'style','neo-impressionism','Neo-Impressionism','Small dots or strokes of pure colour side by side, such as Seurat and Signac.',1,0,0,'Neo-Impressionism',1);
INSERT INTO "list_entries" VALUES(33,'style','northern renaissance','Northern Renaissance','Detailed art from the Low Countries and Germany in the 1400s and 1500s, such as Van Eyck and Dürer.',1,0,0,'Northern Renaissance',1);
INSERT INTO "list_entries" VALUES(34,'style','pop art','Pop Art','Images from advertising, comics and everyday things, from the 1950s and 1960s.',1,0,0,'Pop Art',1);
INSERT INTO "list_entries" VALUES(35,'style','post-impressionism','Post-Impressionism','After Impressionism: strong colour, firm outlines and personal expression, such as Van Gogh, Cézanne and Gauguin.',1,0,0,'Post-Impressionism',1);
INSERT INTO "list_entries" VALUES(36,'style','pre-raphaelite','Pre-Raphaelite','Bright, detailed British paintings of legends and poems, from about 1848 to 1900.',1,0,0,'Pre-Raphaelite',1);
INSERT INTO "list_entries" VALUES(37,'style','realism','Realism','Ordinary people and places shown as they are, without making them prettier, mostly 1840 to 1880.',1,0,0,'Realism',1);
INSERT INTO "list_entries" VALUES(38,'style','rococo','Rococo','Light, playful and ornate art of the 1700s, with soft colours, gardens and parties.',1,0,0,'Rococo',1);
INSERT INTO "list_entries" VALUES(39,'style','romanticism','Romanticism','Strong feeling and the power of nature, from about 1790 to 1850, such as Turner and Friedrich.',1,0,0,'Romanticism',1);
INSERT INTO "list_entries" VALUES(40,'style','shin-hanga','Shin-hanga','Japanese woodblock prints from about 1915 to 1960 that renewed ukiyo-e with Western light, such as Hasui.',1,0,0,'Shin-hanga',1);
INSERT INTO "list_entries" VALUES(41,'style','surrealism','Surrealism','Dreamlike, impossible scenes from the 1920s on, such as Dalí and Magritte.',1,0,0,'Surrealism',1);
INSERT INTO "list_entries" VALUES(42,'style','symbolism','Symbolism','Mysterious images of ideas, dreams and moods, from about 1880 to 1910.',1,0,0,'Symbolism',1);
INSERT INTO "list_entries" VALUES(43,'style','ukiyo-e','Ukiyo-e','Japanese woodblock prints and paintings of the Edo period, about 1600 to 1868.',1,0,0,'Ukiyo-e',1);
INSERT INTO "list_entries" VALUES(44,'tag','landscape','landscape','Open country, fields, hills or valleys are the main subject.',1,0,0,'landscape',1);
INSERT INTO "list_entries" VALUES(45,'tag','seascape','seascape','The sea or the coast is the main subject.',1,0,0,'seascape',1);
INSERT INTO "list_entries" VALUES(46,'tag','harbour','harbour','Ships at a quay, a port or a harbour town.',1,0,0,'harbour',1);
INSERT INTO "list_entries" VALUES(47,'tag','river','river','A river, a canal or a stream plays a large part.',1,0,0,'river',1);
INSERT INTO "list_entries" VALUES(48,'tag','lake','lake','A lake or a pond plays a large part.',1,0,0,'lake',1);
INSERT INTO "list_entries" VALUES(49,'tag','mountains','mountains','Mountains or high hills fill much of the picture.',1,0,0,'mountains',1);
INSERT INTO "list_entries" VALUES(50,'tag','forest','forest','Woods, trees or the inside of a forest.',1,0,0,'forest',1);
INSERT INTO "list_entries" VALUES(51,'tag','garden','garden','A garden or a park, planted by people.',1,0,0,'garden',1);
INSERT INTO "list_entries" VALUES(52,'tag','flowers','flowers','Flowers are the subject, in a vase, a field or a garden.',1,0,0,'flowers',1);
INSERT INTO "list_entries" VALUES(53,'tag','still life','still life','Things on a table or a shelf, such as fruit, flowers, vessels or books.',1,0,0,'still life',1);
INSERT INTO "list_entries" VALUES(54,'tag','food and drink','food and drink','Meals, markets, fruit, wine or people eating and drinking.',1,0,0,'food and drink',1);
INSERT INTO "list_entries" VALUES(55,'tag','portrait','portrait','One or a few people shown to be recognised, mostly by their face.',1,0,0,'portrait',1);
INSERT INTO "list_entries" VALUES(56,'tag','self-portrait','self-portrait','The artist shows themself.',1,0,0,'self-portrait',1);
INSERT INTO "list_entries" VALUES(57,'tag','figures','figures','People are the main subject, but not as a portrait.',1,0,0,'figures',1);
INSERT INTO "list_entries" VALUES(58,'tag','nude','nude','A person without clothes is the subject.',1,0,0,'nude',1);
INSERT INTO "list_entries" VALUES(59,'tag','children','children','Children play an important part.',1,0,0,'children',1);
INSERT INTO "list_entries" VALUES(60,'tag','people at work','people at work','People working, such as farmers, fishermen, craftsmen or servants.',1,0,0,'people at work',1);
INSERT INTO "list_entries" VALUES(61,'tag','animals','animals','Animals are the main subject, wild or tame.',1,0,0,'animals',1);
INSERT INTO "list_entries" VALUES(62,'tag','birds','birds','One or more birds are the main subject.',1,0,0,'birds',1);
INSERT INTO "list_entries" VALUES(63,'tag','horses','horses','Horses play an important part.',1,0,0,'horses',1);
INSERT INTO "list_entries" VALUES(64,'tag','dogs','dogs','Dogs play an important part.',1,0,0,'dogs',1);
INSERT INTO "list_entries" VALUES(65,'tag','cats','cats','Cats play an important part.',1,0,0,'cats',1);
INSERT INTO "list_entries" VALUES(66,'tag','city','city','Streets, squares, rooftops or the skyline of a town or city.',1,0,0,'city',1);
INSERT INTO "list_entries" VALUES(67,'tag','street scene','street scene','Everyday life on a street, with people passing by.',1,0,0,'street scene',1);
INSERT INTO "list_entries" VALUES(68,'tag','architecture','architecture','Buildings are the main subject, inside or out.',1,0,0,'architecture',1);
INSERT INTO "list_entries" VALUES(69,'tag','interior','interior','The inside of a room or a house.',1,0,0,'interior',1);
INSERT INTO "list_entries" VALUES(70,'tag','village','village','A village or small houses in the country.',1,0,0,'village',1);
INSERT INTO "list_entries" VALUES(71,'tag','boats','boats','Boats or ships are an important part of the picture.',1,0,0,'boats',1);
INSERT INTO "list_entries" VALUES(72,'tag','religious scene','religious scene','A story or a figure from a religion, such as the Bible or the lives of saints.',1,0,0,'religious scene',1);
INSERT INTO "list_entries" VALUES(73,'tag','mythology','mythology','Gods, heroes or legends, such as those of Greece and Rome.',1,0,0,'mythology',1);
INSERT INTO "list_entries" VALUES(74,'tag','historical scene','historical scene','An event from history, such as a battle or a coronation.',1,0,0,'historical scene',1);
INSERT INTO "list_entries" VALUES(75,'tag','music and dance','music and dance','People making music, dancing or watching a performance.',1,0,0,'music and dance',1);
INSERT INTO "list_entries" VALUES(76,'tag','spring','spring','Blossom, fresh green and the first warm days.',1,0,0,'spring',1);
INSERT INTO "list_entries" VALUES(77,'tag','summer','summer','Full leaves, ripe fields and strong sunlight.',1,0,0,'summer',1);
INSERT INTO "list_entries" VALUES(78,'tag','autumn','autumn','Coloured leaves, harvests and the end of the year.',1,0,0,'autumn',1);
INSERT INTO "list_entries" VALUES(79,'tag','winter','winter','Bare trees, cold and short days.',1,0,0,'winter',1);
INSERT INTO "list_entries" VALUES(81,'tag','dawn','dawn','Sunrise or the first light of the day.',1,0,0,'dawn',1);
INSERT INTO "list_entries" VALUES(82,'tag','morning','morning','The cool, clear light of the morning.',1,0,0,'morning',1);
INSERT INTO "list_entries" VALUES(83,'tag','midday','midday','High sun and short shadows.',1,0,0,'midday',1);
INSERT INTO "list_entries" VALUES(84,'tag','dusk','Dusk','Dusk or sunset, outdoors.',1,0,1,'evening',1);
INSERT INTO "list_entries" VALUES(86,'tag','oil','oil','Painted in oil paint, on canvas or a panel.',1,0,0,'oil',1);
INSERT INTO "list_entries" VALUES(87,'tag','watercolour','watercolour','Painted in watercolour, thin and transparent on paper.',1,0,0,'watercolour',1);
INSERT INTO "list_entries" VALUES(88,'tag','gouache','gouache','Painted in opaque watercolour on paper.',1,0,0,'gouache',1);
INSERT INTO "list_entries" VALUES(89,'tag','tempera','tempera','Painted in egg tempera, often on a wooden panel with gold.',1,0,0,'tempera',1);
INSERT INTO "list_entries" VALUES(90,'tag','fresco','fresco','Painted on a wall or a ceiling in wet plaster.',1,0,0,'fresco',1);
INSERT INTO "list_entries" VALUES(91,'tag','pastel','pastel','Drawn in soft coloured chalks.',1,0,0,'pastel',1);
INSERT INTO "list_entries" VALUES(92,'tag','drawing','drawing','Drawn with a pencil, chalk, charcoal or a pen.',1,0,0,'drawing',1);
INSERT INTO "list_entries" VALUES(93,'tag','ink','ink','Made with ink and a brush or a pen, as in Chinese and Japanese art.',1,0,0,'ink',1);
INSERT INTO "list_entries" VALUES(94,'tag','etching','etching','Printed from a metal plate with lines bitten in by acid.',1,0,0,'etching',1);
INSERT INTO "list_entries" VALUES(95,'tag','engraving','engraving','Printed from a metal plate with lines cut by hand.',1,0,0,'engraving',1);
INSERT INTO "list_entries" VALUES(96,'tag','woodblock print','woodblock print','Printed from carved wooden blocks, such as Japanese prints.',1,0,0,'woodblock print',1);
INSERT INTO "list_entries" VALUES(97,'tag','lithograph','lithograph','Printed from a flat stone or plate.',1,0,0,'lithograph',1);
INSERT INTO "list_entries" VALUES(98,'tag','screen print','screen print','Printed through a fine screen in flat areas of colour.',1,0,0,'screen print',1);
INSERT INTO "list_entries" VALUES(99,'tag','poster','poster','Made as a poster, to advertise or to announce.',1,0,0,'poster',1);
INSERT INTO "list_entries" VALUES(100,'tag','photograph','photograph','A photograph rather than a painting or a print.',1,0,0,'photograph',1);
INSERT INTO "list_entries" VALUES(101,'tag','collage','collage','Made of pieces of paper, cloth or other things stuck together.',1,0,0,'collage',1);
INSERT INTO "list_entries" VALUES(102,'tag','mosaic','mosaic','Made of small pieces of stone or glass.',1,0,0,'mosaic',1);
INSERT INTO "list_entries" VALUES(103,'collection','top 10','Top 10','',1,0,1,NULL,1);
INSERT INTO "list_entries" VALUES(104,'tag','clouds','Clouds','Any sky with clouds',1,0,1,NULL,1);
INSERT INTO "list_entries" VALUES(105,'collection','new name','New name','',1,0,1,NULL,1);
CREATE TABLE list_proposal (
    one INTEGER PRIMARY KEY CHECK (one = 1),
    proposal TEXT,
    confirmed INTEGER NOT NULL
);
CREATE TABLE list_suggestion_works (
    list_name TEXT NOT NULL,
    name_key TEXT NOT NULL,
    artwork_id TEXT NOT NULL,
    PRIMARY KEY (list_name, name_key, artwork_id)
);
CREATE TABLE list_suggestions (
    list_name TEXT NOT NULL,
    name_key TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    reason TEXT NOT NULL,
    starter INTEGER NOT NULL,
    dismissed INTEGER NOT NULL,
    PRIMARY KEY (list_name, name_key)
);
CREATE TABLE missing_artworks (
    -- What artwork_entries knows it by, which is short and stays when its file changes or
    -- goes missing. No missing one has the number of another artwork.
    number INTEGER PRIMARY KEY,
    id TEXT NOT NULL UNIQUE,
    sha256 TEXT NOT NULL,
    relative_path TEXT NOT NULL,
    title TEXT NOT NULL,
    artist TEXT,
    year INTEGER,
    favorite INTEGER NOT NULL,
    width INTEGER,
    height INTEGER,
    orientation INTEGER,
    format TEXT,
    file_size INTEGER NOT NULL,
    modified_at REAL NOT NULL,
    catalog_order INTEGER NOT NULL DEFAULT 0,
    artist_key TEXT NOT NULL,
    period TEXT NOT NULL,
    search_text TEXT NOT NULL,
    -- The names and folders of all its files, to search in too.
    search_paths TEXT NOT NULL DEFAULT '',
    -- The entry of its style. Its tags and collections are in artwork_entries.
    style_id INTEGER,
    -- What it is: what its folder gives it, or what a user chose.
    kind TEXT NOT NULL,
    curation_status TEXT NOT NULL,
    -- Its details come from a match that no picture confirmed.
    match_not_confirmed INTEGER NOT NULL DEFAULT 0,
    -- Last, because filters and the wall do not read what is below.
    folder_kind TEXT NOT NULL,
    -- Those of its fields, as a JSON object.
    origins TEXT NOT NULL,
    curators_notes TEXT,
    -- What Artwall tells below them, as a JSON list of codes.
    artwalls_notes TEXT NOT NULL DEFAULT '[]',
    -- What the Curator's latest task on it did, as a JSON list of codes, or of
    -- sentences from before those.
    curator_steps TEXT NOT NULL DEFAULT '[]',
    -- The results that the Curator considered without a match, as a JSON list.
    curator_candidates TEXT NOT NULL DEFAULT '[]',
    -- The title is only the name of a file, for want of a better one.
    title_from_name INTEGER NOT NULL DEFAULT 0,
    -- The files whose names told the title, the artist, or the year, as a JSON object.
    names_read TEXT NOT NULL DEFAULT '{}',
    description TEXT
);
INSERT INTO "missing_artworks" VALUES(4,'sha256:5b6cd3377fefbb40884ae4e5957e53bdff835a38e86c405a2f705f43590705e0','5b6cd3377fefbb40884ae4e5957e53bdff835a38e86c405a2f705f43590705e0','Lent out/Moon.png','Moon',NULL,NULL,1,4,4,NULL,'PNG',76,1798433611.2829359,0,'','no-year','moon
','',NULL,'other','not-curated',0,'other','{}',NULL,'[]','[]','[]',1,'{"title": "Lent out/Moon.png"}',NULL);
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
CREATE INDEX artworks_sha256
    ON artworks (sha256);
CREATE INDEX artworks_favorite
    ON artworks (favorite);
CREATE INDEX artworks_catalog_order
    ON artworks (catalog_order, id);
CREATE INDEX artwork_files_path
    ON artwork_files (missing, relative_path);
CREATE UNIQUE INDEX artwork_entries_entry
    ON artwork_entries (entry_id, taken_off, work);
CREATE INDEX former_ids_artwork_id
    ON former_ids (artwork_id);
CREATE INDEX curator_queue_order
    ON curator_queue (busy, place, added);
DELETE FROM "sqlite_sequence";
INSERT INTO "sqlite_sequence" VALUES('list_entries',105);
COMMIT;
PRAGMA application_id = 18;
PRAGMA user_version = 17;
