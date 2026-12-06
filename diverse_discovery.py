"""Cross-market problem-family exploration and non-destructive packet diversification."""
from collections import Counter, defaultdict
from discovery import COUNTRIES
from smart_discovery import query_history
from external_research import require
from query_relevance import fold, relevance, observations

LABELS={
 'home':'Ev ve düzen','cleaning':'Temizlik','pets':'Evcil hayvan','car':'Otomobil',
 'kitchen':'Mutfak','diy':'Tamirat ve hobi','desk':'Masaüstü','garden':'Bahçe ve balkon',
 'bath':'Banyo ve çamaşır','travel':'Seyahat','craft':'El işi ve üretim','outdoor':'Kamp ve açık hava',
 'accessibility':'Günlük kullanım kolaylığı','care':'Giysi ve ayakkabı bakımı','moving':'Taşıma ve depolama','cycling':'Bisiklet aksesuarları'
}
# family | category | Turkish need | en | de | fr | nl | es
DATA="""sink_storage|home|Lavabo altı düzeni|under sink organizer|spülenunterschrank organizer|rangement sous évier|gootsteenkast organizer|organizador bajo fregadero
drawer_space|home|Çekmece bölme|adjustable drawer dividers|schubladentrenner verstellbar|séparateur tiroir|ladeverdeler|separador cajones
vertical_storage|home|Dikey depolama|foldable storage rack|klappbares aufbewahrungsregal|étagère pliable|inklapbaar opbergrek|estante plegable
door_space|home|Kapı arkası alanı|over door storage hooks|türhaken organizer|crochets derrière porte|deurhaken|ganchos detrás puerta
furniture_gap|home|Mobilya boşluğu|sofa gap filler|sofa lückenfüller|comble espace canapé|bank kier opvuller|relleno hueco sofá
pet_fur|cleaning|Yüzeylerde hayvan tüyü|reusable pet hair remover|tierhaarentferner|enlève poils animaux|dierenhaar verwijderaar|quitapelos mascotas
window_tracks|cleaning|Pencere rayı temizliği|window track cleaning brush|fensterrahmen reinigungsbürste|brosse rainures fenêtre|raamrail borstel|cepillo ranuras ventanas
narrow_gaps|cleaning|Dar aralık temizliği|gap cleaning tool|fugenbürste|brosse pour joints|kierenborstel|cepillo para juntas
drain_hair|cleaning|Gider tıkanması|drain hair catcher|abfluss haarsieb|attrape cheveux douche|haarvanger afvoer|atrapapelos desagüe
blind_dust|cleaning|Panjur tozu|window blind cleaning brush|jalousien reinigungsbürste|brosse stores|jaloezie borstel|cepillo persianas
grooming|pets|Hayvan tarama|pet grooming brush|fellpflegebürste hund|brosse toilettage animaux|dierenborstel|cepillo mascotas
slow_feeding|pets|Hızlı mama yeme|slow feeder dog bowl|anti schling napf|gamelle anti glouton|anti schrok voerbak|comedero lento perro
paw_dirt|pets|Pati temizliği|pet paw cleaner|pfotenreiniger hund|nettoyeur pattes chien|hondenpoot reiniger|limpiador patas perro
litter|pets|Kum etrafa saçılması|cat litter trapping mat|katzenstreu matte|tapis litière chat|kattenbak mat|alfombra arenero gato
pet_travel_water|pets|Dışarıda su içirme|portable dog water bottle|hundetrinkflasche|gourde chien|honden drinkfles|botella agua perro
car_gap|car|Koltuk arası eşya düşmesi|car seat gap organizer|auto sitzspalt organizer|rangement entre sièges|autostoel organizer|organizador hueco asiento
trunk|car|Bagaj düzeni|car trunk organizer|kofferraum organizer|organisateur coffre voiture|auto kofferbak organizer|organizador maletero
windscreen|car|Cam erişimi|windshield cleaning tool|scheiben reinigungshelfer|outil nettoyage pare brise|voorruit reiniger|limpiador parabrisas
car_sun|car|Park halinde güneş|foldable windshield sun shade|faltbarer sonnenschutz auto|pare soleil pliable voiture|opvouwbaar zonnescherm auto|parasol plegable coche
lid_storage|kitchen|Tencere kapağı düzeni|adjustable pot lid holder|topfdeckelhalter|support couvercles casseroles|dekselhouder|soporte tapas ollas
splash|kitchen|Tezgaha su sıçraması|sink splash guard|spülbecken spritzschutz|protection éclaboussures évier|spatbeschermer gootsteen|protector salpicaduras fregadero
food_sealing|kitchen|Açılmış paketleri kapatma|bag sealing clips|beutel verschlussclips|pinces fermeture sachets|zak sluitclips|clips cierre bolsas
jar_grip|kitchen|Kavanoz açma|jar opener tool|glasöffner|ouvre bocal|potopener|abridor tarros
food_prep|kitchen|Hazırlık düzeni|adjustable vegetable slicing guide|gemüse schneidhilfe|guide découpe légumes|groente snijhulp|guía corte verduras
screw_handling|diy|Vida tutma|magnetic screw holder|magnetischer schraubenhalter|porte vis magnétique|magnetische schroefhouder|soporte magnético tornillos
corner_measure|diy|Köşe ölçme|contour gauge duplicator|konturenlehre|jauge de contour|profielmal|medidor contornos
drill_alignment|diy|Delik hizalama|adjustable drill guide|bohrhilfe|guide perçage|boorgeleider|guía taladro
furniture_move|diy|Mobilya yer değiştirme|furniture moving sliders|möbelgleiter|patins déplacement meubles|meubelglijders|deslizadores muebles
cable_order|desk|Kablo dağınıklığı|no drill cable management tray|kabelwanne ohne bohren|organisateur câbles bureau|bureau kabel organizer|organizador cables escritorio
laptop_height|desk|Ekran yüksekliği|adjustable laptop stand|laptopständer verstellbar|support ordinateur portable|laptopstandaard|soporte portátil
desk_drawer|desk|Masa altında boş alan|under desk storage drawer|schreibtisch schublade|tiroir sous bureau|lade onder bureau|cajón bajo escritorio
headphone_storage|desk|Kulaklık düzeni|headphone holder|kopfhörerhalter|support casque audio|koptelefoonhouder|soporte auriculares
plant_support|garden|Bitki gövde desteği|plant support clips|pflanzenstütze clips|clips plantes|plantenclips|clips plantas
hose_storage|garden|Hortum toplama|garden hose organizer|gartenschlauchhalter|support tuyau jardin|tuinslanghouder|soporte manguera
balcony_space|garden|Balkon alanı|balcony planter holder|balkon pflanzhalter|support jardinière balcon|balkon plantenbak houder|soporte maceta balcón
plant_watering|garden|Saksı sulama|self watering plant spikes|bewässerungskegel pflanzen|cônes arrosage plantes|watergeefkegels planten|conos riego plantas
drying_space|bath|Küçük alanda kurutma|foldable laundry drying rack|faltbarer wäscheständer|étendoir pliable|inklapbaar droogrek|tendedero plegable
laundry_sort|bath|Çamaşır ayırma|laundry sorting mesh bags|wäschesortiernetze|sacs tri linge|wasnetten sorteren|bolsas clasificación ropa
shower_storage|bath|Duş malzemesi düzeni|no drill shower shelf|duschregal ohne bohren|étagère douche sans perçage|doucherek zonder boren|estante ducha sin taladro
soap_water|bath|Sabun kurutma|self draining soap holder|seifenablage ablauf|porte savon drainant|zeepbakje afvoer|jabonera drenante
travel_compression|travel|Valizde yer kazanma|compression packing cubes|kompressions packwürfel|cubes rangement compression|compressie packing cubes|organizadores compresión maleta
travel_toiletries|travel|Seyahat bakım düzeni|hanging toiletry organizer|hängender kulturbeutel|trousse toilette suspendue|hangende toilettas|neceser colgante
luggage_id|travel|Valiz tanıma|luggage handle wrap|koffergriff band|protection poignée valise|koffer handvat hoes|funda asa maleta
travel_shoes|travel|Ayakkabıyı ayırma|travel shoe storage bags|schuhbeutel reise|sacs chaussures voyage|reisschoenenzak|bolsas zapatos viaje
sewing_align|craft|Dikiş hizalama|magnetic sewing seam guide|magnetische nähführung|guide couture magnétique|magnetische naaigeleider|guía costura magnética
yarn_order|craft|İp dolaşması|yarn holder dispenser|wollhalter|dévidoir laine|garenhouder|dispensador lana
craft_sort|craft|Küçük parça ayırma|bead sorting tray|perlen sortierschale|plateau tri perles|kralen sorteerbak|bandeja clasificar cuentas
paint_clean|craft|Fırça temizliği|paint brush cleaning cup|pinsel reinigungsbecher|pot nettoyage pinceaux|kwasten reinigingsbeker|vaso limpieza pinceles
camp_storage|outdoor|Kamp eşyası asma|camping hanging organizer|camping hängeorganizer|rangement suspendu camping|camping hangorganizer|organizador colgante camping
picnic_mat|outdoor|Islak zeminde oturma|foldable waterproof picnic mat|faltbare picknickdecke wasserdicht|tapis pique nique imperméable|waterdichte picknickmat|manta picnic impermeable
tent_order|outdoor|Çadır içi düzen|tent storage pockets|zelt organizer taschen|poches rangement tente|tent opbergzakken|bolsillos organizador tienda
zip_grip|accessibility|Fermuar tutma|easy grip zipper pulls|reißverschluss griffverlängerung|tirette fermeture facile|rits trekker verlenging|tirador cremallera fácil
key_grip|accessibility|Anahtar kavrama|large grip key turner|schlüssel drehhilfe|tourne clé ergonomique|sleuteldraaier|girador llaves
reach_grip|accessibility|Uzanma gerektiren işler|foldable reacher grabber|faltbare greifzange|pince de préhension pliable|opvouwbare grijper|pinza alcance plegable
bottle_grip|accessibility|Şişe kapağı açma|multi size bottle cap opener|flaschenöffner schraubverschluss|ouvre bouchons multitailles|flessendop opener|abridor tapas botellas
shoe_clean|care|Ayakkabı temizliği|shoe cleaning brush kit|schuhreinigungsbürste|brosse nettoyage chaussures|schoenreinigingsborstel|cepillo limpieza zapatos
shoe_shape|care|Ayakkabı formu|adjustable shoe crease protector|schuh knickschutz|protection plis chaussures|schoen kreukbeschermer|protector arrugas zapatillas
garment_storage|care|Giysi kırışma ve toz|foldable garment cover|faltbarer kleidersack|housse vêtements pliable|kledinghoes opvouwbaar|funda ropa plegable
hanger_space|care|Askı alanı|space saving hanger connector|kleiderbügel platzsparend verbinder|connecteur cintres gain place|kledinghanger verbindingshaak|conector perchas ahorro espacio
box_carry|moving|Kutu taşıma|adjustable box carrying straps|karton tragegurte|sangles transport cartons|dozen draagbanden|correas transporte cajas
bag_storage|moving|Poşet toplama|plastic bag dispenser|tütenspender|distributeur sacs plastiques|plastic zakjes dispenser|dispensador bolsas plástico
vacuum_storage|moving|Hacimli eşya saklama|manual vacuum storage bags|vakuumbeutel handpumpe|sacs compression sous vide|vacuüm opbergzakken|bolsas vacío almacenamiento
bike_storage|cycling|Bisiklet eşya düzeni|bicycle frame storage bag|fahrrad rahmentasche|sacoche cadre vélo|fiets frametas|bolsa cuadro bicicleta
bike_wall|cycling|Bisikleti depolama|bicycle wall storage hook|fahrrad wandhalter|crochet mural vélo|fiets muurhaak|gancho pared bicicleta
bike_clean|cycling|Zincir temizliği|bicycle chain cleaning brush|fahrrad kettenbürste|brosse chaîne vélo|fiets kettingborstel|cepillo cadena bicicleta"""
FAMILIES={}
for line in DATA.splitlines():
    family,cat,label,*terms=line.split('|')
    FAMILIES[family]={'category':cat,'label':label,'terms':dict(zip(('en','de','fr','nl','es'),terms))}
# Old query spellings remain mapped for historical exposure and existing packets.
OLD={
 'sink_storage':['unter spule organizer'], 'pet_fur':['tierhaarentferner wiederverwendbar','reusable pet hair remover'],
 'grooming':['tierpflege bürste'], 'cable_order':['desk cable organizer','cable management clips','kabelhalter clips','schreibtisch kabel organizer','auto kabelhalter','car cable holder'],
 'plant_support':['pflanzen clips','adjustable plant tie','pflanzenbinder'], 'drawer_space':['space saving drawer divider','schubladentrenner'],
 'vertical_storage':['platzsparendes regal'], 'paw_dirt':['pfotenreiniger'], 'litter':['cat litter scoop','katzenstreu schaufel'],
 'windscreen':['car windshield cleaning tool'], 'corner_measure':['corner measuring tool','winkel messwerkzeug'],
 'drill_alignment':['bohrhilfe'], 'narrow_gaps':['gap cleaning tool'], 'pet_fur':['tierhaarentferner wiederverwendbar','reusable pet hair remover','tüy temizleme eldiveni','laundry pet hair remover'],
 'laptop_height':['adjustable laptop stand'], 'slow_feeding':['anti schling napf']
}
TERM_FAMILY={fold(t):f for f,v in FAMILIES.items() for t in v['terms'].values()}
TERM_FAMILY.update({fold(t):f for f,terms in OLD.items() for t in terms})
CATEGORIES={c:(label,{lang:[v['terms'][lang] for v in FAMILIES.values() if v['category']==c] for lang in ('en','de','fr','nl','es')}) for c,label in LABELS.items()}
def family_for(term):return TERM_FAMILY.get(fold(term))

def category_plan(countries,per_country=2,categories=None,runs=()):
    require(isinstance(countries,list) and bool(countries) and all(isinstance(c,str) and c in COUNTRIES for c in countries),'Geçerli ülke seçin')
    require(type(per_country) is int and 1<=per_country<=7,'Ülke başına 1–7 sorgu')
    categories=list(LABELS) if categories is None else categories
    require(isinstance(categories,list) and bool(categories) and all(isinstance(c,str) and c in LABELS for c in categories),'En az bir geçerli kategori seçin')
    countries=list(dict.fromkeys(countries));categories=list(dict.fromkeys(categories))
    history=query_history(runs);exposure=Counter();cat_exposure=Counter()
    for (country,term),item in history.items():
        f=family_for(term)
        if f:
            exposure[f]+=item['attempts'];cat_exposure[FAMILIES[f]['category']]+=item['attempts']
    used=Counter();cat_used=Counter();country_used=defaultdict(set);country_cat=Counter();out=[]
    for _ in range(per_country):
        for country in countries:
            if len(out)>=21:return out
            options=[]
            for f,v in FAMILIES.items():
                cat=v['category']
                if cat not in categories or f in country_used[country]:continue
                term=v['terms'][COUNTRIES[country]]
                old=history.get((country,' '.join(term.casefold().split())))
                if old and old['last_status']=='failed':continue
                # Hard preference for new problem families globally, then balance categories.
                rank=(used[f],exposure[f],cat_used[cat],country_cat[country,cat],cat_exposure[cat],(old or {}).get('attempts',0),f)
                options.append((rank,f,v,term,old))
            if not options:continue
            _,f,v,term,old=min(options,key=lambda x:x[0]);cat=v['category']
            out.append({'country':country,'term':term,'category':cat,'source':LABELS[cat],'family':f,'family_label':v['label'],'attempts':(old or {}).get('attempts',0),'score':max(0,100-15*min(exposure[f],5)-10*used[f]),'reason':'Yeni problem ailesi' if not exposure[f] and not used[f] else 'Kategori dengesi; daha önce görülen aile'})
            used[f]+=1;cat_used[cat]+=1;country_used[country].add(f);country_cat[country,cat]+=1
    return out

def cluster_family(g,rows):
    votes=Counter()
    for a in rows:
        for q in observations(a):
            f=family_for(q)
            if f and relevance(a,q)['state']=='relevant':votes[f]+=1
    # Known family based on matched query only; never call a weak match a product identity.
    if votes:return sorted(votes,key=lambda f:(-votes[f],f))[0]
    return None

def creative_keys(rows):
    return {n for a in rows for n in (a.get('media_files') or []) if isinstance(n,str) and n}

def diverse_groups(groups,prior_refs,limit,all_clusters=()):
    """Round-robin families, one exact creative representative first.
    Deferred clusters remain eligible for later packets. Never merge ad IDs.
    """
    covered_media=set();covered_family=Counter()
    for g in all_clusters:
        rows=[a for a in g['ads'] if a['ref'] in prior_refs]
        if rows:
            covered_media.update(creative_keys(rows))
            f=cluster_family(g,rows)
            if f:covered_family[f]+=1
    pending=[]
    for g,rows in groups:
        f=cluster_family(g,rows)
        pending.append((g,rows,f,creative_keys(rows)))
    chosen=[];used_media=set();used_family=Counter()
    while pending and len(chosen)<limit:
        def rank(item):
            g,rows,f,media=item
            # All unseen creatives and distinct known families get a chance before repeats.
            duplicate=bool(media & used_media)
            old=bool(media & covered_media)
            bucket=f or 'unknown'
            return (duplicate,used_family[bucket],old,covered_family[bucket],-g.get('v3',{}).get('priority_score',0),-g.get('score',0),g['id'])
        item=min(pending,key=rank);pending.remove(item)
        g,rows,f,media=item
        chosen.append((g,rows));used_family[f or 'unknown']+=1;used_media.update(media)
    return chosen
