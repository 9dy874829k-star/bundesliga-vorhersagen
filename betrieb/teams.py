"""Namen der weiteren Ligen: The Odds API -> (Kurzname, Name in den Ergebnisdaten). Unbekannte Namen bleiben, wie sie sind, dann ohne eigenes Modell."""
EPL = {"Arsenal": ("Arsenal", "Arsenal"), "Aston Villa": ("Aston Villa", "Aston Villa"), "Bournemouth": ("Bournemouth", "Bournemouth"), "Brentford": ("Brentford", "Brentford"),
       "Brighton and Hove Albion": ("Brighton", "Brighton"), "Chelsea": ("Chelsea", "Chelsea"), "Coventry City": ("Coventry", "Coventry"), "Crystal Palace": ("Crystal Palace", "Crystal Palace"),
       "Everton": ("Everton", "Everton"), "Fulham": ("Fulham", "Fulham"), "Hull City": ("Hull", "Hull"), "Ipswich Town": ("Ipswich", "Ipswich"), "Leeds United": ("Leeds", "Leeds"),
       "Liverpool": ("Liverpool", "Liverpool"), "Manchester City": ("Man City", "Man City"), "Manchester United": ("Man United", "Man United"), "Newcastle United": ("Newcastle", "Newcastle"),
       "Nottingham Forest": ("Nottingham", "Nott'm Forest"), "Sunderland": ("Sunderland", "Sunderland"), "Tottenham Hotspur": ("Tottenham", "Tottenham")}
LALIGA = {"Alavés": ("Alavés", "Alaves"), "Athletic Bilbao": ("Bilbao", "Ath Bilbao"), "Atlético Madrid": ("Atlético", "Ath Madrid"), "Barcelona": ("Barcelona", "Barcelona"),
          "Real Betis": ("Betis", "Betis"), "Celta Vigo": ("Celta Vigo", "Celta"), "Elche CF": ("Elche", "Elche"), "Espanyol": ("Espanyol", "Espanol"), "Getafe": ("Getafe", "Getafe"),
          "Deportivo La Coruña": ("La Coruña", "La Coruna"), "Levante": ("Levante", "Levante"), "Málaga": ("Málaga", "Malaga"), "CA Osasuna": ("Osasuna", "Osasuna"),
          "Real Madrid": ("Real Madrid", "Real Madrid"), "Real Racing Club de Santander": ("Santander", "Santander"), "Sevilla": ("Sevilla", "Sevilla"),
          "Real Sociedad": ("Sociedad", "Sociedad"), "Valencia": ("Valencia", "Valencia"), "Rayo Vallecano": ("Vallecano", "Vallecano"), "Villarreal": ("Villarreal", "Villarreal")}
ELC = {"Birmingham City": ("Birmingham", "Birmingham"), "Blackburn Rovers": ("Blackburn", "Blackburn"), "Bolton Wanderers": ("Bolton", "Bolton"), "Bristol City": ("Bristol City", "Bristol City"), "Burnley": ("Burnley", "Burnley"),
       "Cardiff City": ("Cardiff", "Cardiff"), "Charlton Athletic": ("Charlton", "Charlton"), "Derby County": ("Derby", "Derby"), "Lincoln City": ("Lincoln", "Lincoln"), "Middlesbrough": ("Middlesbrough", "Middlesbrough"),
       "Millwall": ("Millwall", "Millwall"), "Norwich City": ("Norwich", "Norwich"), "Portsmouth": ("Portsmouth", "Portsmouth"), "Preston North End": ("Preston", "Preston"), "Queens Park Rangers": ("QPR", "QPR"),
       "Sheffield United": ("Sheffield United", "Sheffield United"), "Southampton": ("Southampton", "Southampton"), "Stoke City": ("Stoke", "Stoke"), "Swansea City": ("Swansea", "Swansea"), "Watford": ("Watford", "Watford"),
       "West Bromwich Albion": ("West Brom", "West Brom"), "West Ham United": ("West Ham", "West Ham"), "Wolverhampton Wanderers": ("Wolves", "Wolves"), "Wrexham AFC": ("Wrexham", "Wrexham")}
LALIGA2 = {"AD Ceuta FC": ("Ceuta", "Ceuta"), "Albacete": ("Albacete", "Albacete"), "Almería": ("Almería", "Almeria"), "Andorra CF": ("Andorra", "Andorra"), "Burgos CF": ("Burgos", "Burgos"), "CD Castellón": ("Castellón", "Castellon"),
           "CD Eldense": ("Eldense", "Eldense"), "Celta Fortuna": ("Celta B", "Celta B"), "Cádiz CF": ("Cádiz", "Cadiz"), "Córdoba": ("Córdoba", "Cordoba"), "Girona FC": ("Girona", "Girona"), "Granada CF": ("Granada", "Granada"),
           "Las Palmas": ("Las Palmas", "Las Palmas"), "Leganés": ("Leganés", "Leganes"), "Mallorca": ("Mallorca", "Mallorca"), "Oviedo": ("Oviedo", "Oviedo"), "Real Sociedad B": ("Sociedad B", "Sociedad B"),
           "Real Valladolid CF": ("Valladolid", "Valladolid"), "SD Eibar": ("Eibar", "Eibar"), "Sabadell FC": ("Sabadell", "Sabadell"), "Sporting Gijón": ("Gijón", "Sp Gijon"), "Tenerife": ("Tenerife", "Tenerife")}
_NFL = """Arizona Cardinals ARI;Atlanta Falcons ATL;Baltimore Ravens BAL;Buffalo Bills BUF;Carolina Panthers CAR;Chicago Bears CHI;Cincinnati Bengals CIN;Cleveland Browns CLE;Dallas Cowboys DAL;Denver Broncos DEN;Detroit Lions DET;Green Bay Packers GB;Houston Texans HOU;Indianapolis Colts IND;Jacksonville Jaguars JAX;Kansas City Chiefs KC;Los Angeles Rams LA;Los Angeles Chargers LAC;Las Vegas Raiders LV;Miami Dolphins MIA;Minnesota Vikings MIN;New England Patriots NE;New Orleans Saints NO;New York Giants NYG;New York Jets NYJ;Philadelphia Eagles PHI;Pittsburgh Steelers PIT;Seattle Seahawks SEA;San Francisco 49ers SF;Tampa Bay Buccaneers TB;Tennessee Titans TEN;Washington Commanders WAS"""
NFL = {n: (n.split()[-1], k) for n, k in (x.rsplit(" ", 1) for x in _NFL.split(";"))}
UCL = {"AEK Athens": "AEK Athen", "AS Roma": "Rom", "Atlético Madrid": "Atlético", "Bayern Munich": "Bayern", "Bodø/Glimt": "Bodø/Glimt", "Borussia Dortmund": "Dortmund", "Club Brugge": "Brügge",
       "Fenerbahce": "Fenerbahçe", "Inter Milan": "Inter", "Manchester City": "Man City", "Manchester United": "Man United", "Napoli": "Neapel", "Paris Saint Germain": "Paris",
       "PSV Eindhoven": "Eindhoven", "RB Leipzig": "Leipzig", "RC Lens": "Lens", "Real Betis": "Betis", "Shakhtar Donetsk": "Donezk", "Slavia Praha": "Slavia Prag", "Sporting Lisbon": "Sporting",
       "ŠK Slovan Bratislava": "Bratislava", "VfB Stuttgart": "Stuttgart", "Bayer Leverkusen": "Leverkusen", "Eintracht Frankfurt": "Frankfurt"}
TABELLE = {"epl": EPL, "laliga": LALIGA, "elc": ELC, "laliga2": LALIGA2, "nfl": NFL}


def kurz(liga, name):
    if liga in TABELLE:
        return TABELLE[liga].get(name, (name, None))[0]
    if liga == "ucl":
        return UCL.get(name, name)
    if liga == "nba":
        return "Trail Blazers" if name.endswith("Trail Blazers") else name.split()[-1]
    return name


def daten_name(liga, name):
    return TABELLE.get(liga, {}).get(name, (None, None))[1]
