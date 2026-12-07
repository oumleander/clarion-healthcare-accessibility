from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import re
import html
import folium
import geopandas as gpd
from folium.plugins import MarkerCluster
from streamlit_folium import st_folium


st.set_page_config(
    page_title="Santé – Tanger-Tétouan-Al Hoceima",
    page_icon="🏥",
    layout="wide",
)

APP_DIR = Path(__file__).resolve().parent
DEFAULT_FILE = APP_DIR / "donnees_sante_csv.csv"
PROJ_FILE = APP_DIR / "proj_dem_2024_2030.xlsx"
if not DEFAULT_FILE.exists() and (APP_DIR / "Data" / "Processed" / "donnees_sante_csv.csv").exists():
    DEFAULT_FILE = APP_DIR / "Data" / "Processed" / "donnees_sante_csv.csv"
if not PROJ_FILE.exists() and (APP_DIR / "Data" / "Processed" / "proj_dem_2024_2030.xlsx").exists():
    PROJ_FILE = APP_DIR / "Data" / "Processed" / "proj_dem_2024_2030.xlsx"
PREFIX = "Ratio Habitants par "
REGION = "Région TTA"

SHORT_NAMES = {
    "Al Hoceima Province": "Al Hoceima",
    "Chefchaouen Province": "Chefchaouen",
    "Fahs-Anjra Province": "Fahs-Anjra",
    "Larache Province": "Larache",
    "Prefecture de M diq Fnideq": "M'diq-Fnideq",
    "Province d Ouezzane": "Ouezzane",
    "Prefecture of Tangier Assilah": "Tanger-Assilah",
    "Tetouan Province": "Tétouan",
    "Regional Level (R)": REGION,
}

PROJ_NAMES = {
    "region": REGION,
    "tanger-assilah": "Tanger-Assilah",
    "tetouan": "Tétouan",
    "larache": "Larache",
    "chefchaouen": "Chefchaouen",
    "hoceima": "Al Hoceima",
    "ouezzane": "Ouezzane",
    "m'diq fnieq": "M'diq-Fnideq",
    "fahs-anjra": "Fahs-Anjra",
}

POP = "Population totale"
POP_R = "Population rurale"
POP_U = "Population urbaine"

GROUPS = {
    "Professionnels de santé": [
        "Ratio Habitants par medecin (Public + Privé)",
        "Ratio Habitants par medecin (Public)",
        "Ratio Habitants par medecin dentiste (Public + Privé)",
        "Ratio Habitants par medecin dentiste (Public)",
        "Ratio Habitants par infirmier (Public)",
    ],
    "Hôpital & plateau technique": [
        "Ratio Habitants par lit hospitalier (Public + Privé)",
        "Ratio Habitants par lit hospitalier (Public)",
        "Ratio Habitants par Scanner (Public)",
        "Ratio Habitants par IRM (Public)",
    ],
    "Soins de santé primaires (ESSP / RESSP)": [
        "Ratio Habitants par ESSP (Total)",
        "Ratio Habitants par ESSP (Rural)",
        "Ratio Habitants par ESSP (Urbain)",
        "Ratio Habitants par médecin du RESSP (Total)",
        "Ratio Habitants par médecin du RESSP (Rural)",
        "Ratio Habitants par médecin du RESSP (Urbain)",
        "Ratio Habitants par infirmier du RESSP (Total)",
        "Ratio Habitants par infirmier du RESSP (Rural)",
        "Ratio Habitants par infirmier du RESSP (Urbain)",
    ],
    "Pharmacie": [
        "Ratio Habitants par officine de pharmacie (Total)",
        "Ratio Habitants par officine de pharmacie (Rural)",
        "Ratio Habitants par officine de pharmacie (Urbain)",
    ],
}
RATIO_COLS = [c for cols in GROUPS.values() for c in cols]

# Couples rural / urbain / total pour l'analyse d'accessibilité
SERVICES = {
    "Établissements de soins primaires (ESSP)": "ESSP",
    "Médecins du RESSP": "médecin du RESSP",
    "Infirmiers du RESSP": "infirmier du RESSP",
    "Officines de pharmacie": "officine de pharmacie",
}

# Indicateurs pour lesquels une estimation du besoin en « unités » a un sens
DEFICIT_COLS = [
    "Ratio Habitants par medecin (Public + Privé)",
    "Ratio Habitants par medecin (Public)",
    "Ratio Habitants par medecin dentiste (Public + Privé)",
    "Ratio Habitants par infirmier (Public)",
    "Ratio Habitants par lit hospitalier (Public + Privé)",
    "Ratio Habitants par lit hospitalier (Public)",
    "Ratio Habitants par Scanner (Public)",
    "Ratio Habitants par ESSP (Total)",
    "Ratio Habitants par médecin du RESSP (Total)",
    "Ratio Habitants par infirmier du RESSP (Total)",
    "Ratio Habitants par officine de pharmacie (Total)",
]

# Ressources mises en avant pour les besoins futurs
MED = "Ratio Habitants par medecin (Public + Privé)"
INF = "Ratio Habitants par infirmier (Public)"
DEFAULT_NEED_RES = [MED, INF]

DEFAULT_COMPOSITE = [
    "Ratio Habitants par medecin (Public + Privé)",
    "Ratio Habitants par infirmier (Public)",
    "Ratio Habitants par medecin dentiste (Public + Privé)",
    "Ratio Habitants par lit hospitalier (Public + Privé)",
    "Ratio Habitants par ESSP (Total)",
    "Ratio Habitants par médecin du RESSP (Total)",
    "Ratio Habitants par officine de pharmacie (Total)",
]

NEED_MODES = [
    "Maintien du ratio actuel",
    "Moyenne régionale",
    "Meilleure province",
    "Moyenne régionale améliorée",
]


def label(col: str) -> str:
    """Libellé lisible d'un indicateur."""
    return col.replace(PREFIX, "Hab. / ").replace("medecin", "médecin")


def unit_name(col: str) -> str:
    """Nom de l'unité (médecin, infirmier, lit...) d'un indicateur."""
    txt = label(col).replace("Hab. / ", "")
    return txt.split(" (")[0]


def fmt(x, d: int = 0) -> str:
    """Format français : espace comme séparateur de milliers."""
    if x is None or pd.isna(x):
        return "n.d."
    return f"{x:,.{d}f}".replace(",", " ")


def names(idx) -> str:
    return ", ".join(map(str, idx))


def analysis(points, title: str = "🔎 Analyse des données"):
    """Encadré d'analyse placé sous chaque graphique / tableau."""
    pts = [x for x in points if x]
    if not pts:
        return
    with st.container(border=True):
        st.markdown(f"**{title}**")
        st.markdown("\n".join(f"- {x}" for x in pts))


@st.cache_data(show_spinner=False)
def load_data(source) -> pd.DataFrame:
    df = pd.read_csv(source, sep=";", encoding="utf-8-sig")
    df = df.loc[:, ~df.columns.str.startswith("Unnamed")]
    df = df.drop(columns=["nom excel", "nom dand qgis"], errors="ignore")
    df = df.dropna(subset=["area", "reference_year"]).copy()
    df["reference_year"] = df["reference_year"].astype(int)
    df["territoire"] = df["area"].str.strip().map(SHORT_NAMES).fillna(df["area"].str.strip())
    df["niveau"] = df["geographic_level"].map({"P": "Province", "R": "Région"})
    return df.sort_values(["niveau", "territoire", "reference_year"]).reset_index(drop=True)



@st.cache_data(show_spinner=False)
def load_projection(source) -> pd.DataFrame:
    """
    Charge les projections démographiques.
    Index : année
    Colonnes : région et provinces.
    """

    raw = pd.read_excel(source, header=None, dtype=object)

    # Normalisation des cellules utilisées comme en-têtes
    def normalize_header(value):
        if pd.isna(value):
            return ""
        return str(value).strip().lower().replace("\u00a0", " ")

    # Recherche de la ligne contenant l'en-tête "region"
    header_mask = raw.apply(
        lambda row: row.map(normalize_header).eq("region").any(),
        axis=1
    )

    if not header_mask.any():
        raise ValueError(
            "Impossible de trouver la colonne 'region' "
            "dans le fichier de projection."
        )

    header_row = header_mask[header_mask].index[0]

    header = raw.loc[header_row].map(normalize_header)

    # Position de la colonne région
    region_positions = np.where(header.values == "region")[0]

    if len(region_positions) == 0:
        raise ValueError("Colonne 'region' introuvable.")

    region_pos = int(region_positions[0])

    # L'année doit se trouver juste avant la région
    year_pos = region_pos - 1

    if year_pos < 0:
        raise ValueError("Colonne année introuvable.")

    # Extraction des données après l'en-tête
    body = raw.iloc[header_row + 1:].copy()

    # Conversion des années
    years = pd.to_numeric(
        body.iloc[:, year_pos].astype(str).str.replace(",", ".", regex=False),
        errors="coerce"
    )

    valid = years.between(1900, 2200)

    body = body.loc[valid].copy()
    years = years.loc[valid].astype(int)

    if body.empty:
        raise ValueError("Aucune année valide dans le fichier.")

    # Conversion des valeurs numériques
    def to_numeric(series):
        return pd.to_numeric(
            series.astype(str)
                  .str.strip()
                  .str.replace("\u00a0", "", regex=False)
                  .str.replace(" ", "", regex=False)
                  .str.replace(",", ".", regex=False),
            errors="coerce"
        )

    out = {}

    for pos in range(region_pos, raw.shape[1]):

        key = header.iloc[pos]

        if key in PROJ_NAMES:
            territory = PROJ_NAMES[key]
            out[territory] = to_numeric(body.iloc[:, pos]).values

    # Vérification des territoires attendus
    expected = set(PROJ_NAMES.values())
    missing = expected - set(out.keys())

    if missing:
        raise ValueError(
            f"Territoires absents du fichier de projection : {missing}"
        )

    # Construction du tableau final
    proj = pd.DataFrame(out, index=years.values)

    proj.index.name = "Année"

    # Suppression des lignes entièrement vides
    proj = proj.dropna(how="all").sort_index()

    # Vérification des années dupliquées
    if proj.index.duplicated().any():
        raise ValueError("Certaines années apparaissent plusieurs fois.")

    return proj


def density(ratio, per: int = 10_000):
    """Convertit un ratio hab./unité en densité pour 10 000 habitants."""
    return per / ratio


def composite_index(p: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """Indice 0-100 : densité min-max entre provinces, moyenne sur les indicateurs."""
    dens = density(p[cols])
    span = (dens.max() - dens.min()).replace(0, np.nan)
    norm = (dens - dens.min()) / span * 100
    out = pd.DataFrame(
        {
            "Indice d'accessibilité": norm.mean(axis=1, skipna=True),
            "Indicateurs disponibles": norm.notna().sum(axis=1),
        }
    )
    return out, norm


def corr_strength(r: float) -> str:
    a = abs(r)
    if a >= 0.7:
        return "forte"
    if a >= 0.4:
        return "modérée"
    return "faible"


# Centres approximatifs des provinces (latitude, longitude) pour les cartes à bulles
PROV_COORDS = {
    "Tanger-Assilah": (35.77, -5.80),
    "Fahs-Anjra": (35.74, -5.62),
    "M'diq-Fnideq": (35.72, -5.33),
    "Tétouan": (35.50, -5.38),
    "Larache": (35.05, -6.00),
    "Ouezzane": (34.80, -5.57),
    "Chefchaouen": (35.10, -5.20),
    "Al Hoceima": (35.00, -4.00),
}
LITTORAL = {"Tanger-Assilah", "Fahs-Anjra", "M'diq-Fnideq", "Tétouan", "Larache", "Al Hoceima"}


def province_map(values, title, scale="RdYlGn_r", size=None, decimals=0, extra=None, key=None):
    """Carte à bulles par province (couleur = valeur, taille = `size` ou la valeur) + analyse spatiale."""
    s = pd.Series(values).dropna()
    s = s[s.index.isin(PROV_COORDS)]
    if s.empty:
        return
    df = pd.DataFrame({"Province": s.index, "Valeur": s.values})
    df["lat"] = [PROV_COORDS[t][0] for t in df["Province"]]
    df["lon"] = [PROV_COORDS[t][1] for t in df["Province"]]
    if size is not None:
        sz = pd.Series(size).reindex(s.index).astype(float)
        sz = sz.fillna(sz.mean() if sz.notna().any() else 1.0)
    elif (s > 0).all():
        sz = s.astype(float)
    else:
        sz = pd.Series(1.0, index=s.index)
    df["Taille"] = np.maximum(sz.values, 1e-9)

    map_fn = getattr(px, "scatter_map", None)
    kwargs = dict(
        lat="lat", lon="lon", size="Taille", color="Valeur", text="Province", hover_name="Province",
        hover_data={"Valeur": ":,.%df" % decimals, "lat": False, "lon": False, "Taille": False},
        color_continuous_scale=scale, size_max=48, zoom=6.6, center=dict(lat=35.3, lon=-5.2), height=470,
    )
    if map_fn is None:
        fig = px.scatter_mapbox(df, mapbox_style="open-street-map", **kwargs)
    else:
        fig = map_fn(df, **kwargs)
        fig.update_layout(map_style="open-street-map")
    fig.update_layout(margin=dict(l=0, r=0, t=0, b=0), coloraxis_colorbar=dict(title=""))
    st.plotly_chart(fig, width="stretch", key=key)

    pts = [
        f"{title} : valeur la plus élevée à **{s.idxmax()}** ({fmt(s.max(), decimals)}), "
        f"la plus faible à **{s.idxmin()}** ({fmt(s.min(), decimals)})."
    ]
    if len(s) >= 5:
        lon = df["lon"].values
        lat = df["lat"].values
        r_lon = np.corrcoef(s.values, lon)[0, 1] if s.std() > 0 else 0
        r_lat = np.corrcoef(s.values, lat)[0, 1] if s.std() > 0 else 0
        dirs = []
        if abs(r_lon) >= 0.5:
            dirs.append("d'ouest en est" if r_lon > 0 else "d'est en ouest")
        if abs(r_lat) >= 0.5:
            dirs.append("du sud vers le nord" if r_lat > 0 else "du nord vers le sud")
        if dirs:
            pts.append(
                f"Gradient géographique : les valeurs augmentent {' et '.join(dirs)} "
                f"(corrélation avec la longitude r = {r_lon:.2f}, avec la latitude r = {r_lat:.2f})."
            )
        else:
            pts.append("Aucun gradient géographique net (ni est-ouest, ni nord-sud) : "
                       f"r = {r_lon:.2f} avec la longitude, {r_lat:.2f} avec la latitude.")
    lit = s[s.index.isin(LITTORAL)]
    inte = s[~s.index.isin(LITTORAL)]
    if len(lit) >= 2 and len(inte) >= 1 and inte.mean() != 0:
        diff = (lit.mean() / inte.mean() - 1) * 100
        pts.append(
            f"Provinces littorales : moyenne {fmt(lit.mean(), decimals)} contre {fmt(inte.mean(), decimals)} "
            f"pour l'intérieur ({names(inte.index)}), soit {diff:+.0f} % d'écart."
        )
    analysis(pts + (extra or []), title="🗺️ Lecture de la carte")


def units_needed(x):
    """Arrondi à l'unité supérieure d'un besoin (jamais négatif)."""
    return np.maximum(np.ceil(np.clip(x, 0, None) - 1e-6), 0)


st.sidebar.title("Paramètres")
uploaded = st.sidebar.file_uploader("Charger un autre CSV (séparateur « ; »)", type="csv")
uploaded_proj = st.sidebar.file_uploader("Charger une autre projection démographique (.xlsx)", type="xlsx")

if uploaded is not None:
    data = load_data(uploaded)
elif DEFAULT_FILE.exists():
    data = load_data(DEFAULT_FILE)
else:
    st.error(
        "Fichier `donnees_sante_csv.csv` introuvable. Placez-le à côté de `app.py` "
        "ou chargez-le depuis la barre latérale."
    )
    st.stop()

if uploaded_proj is not None:
    proj = load_projection(uploaded_proj)

elif PROJ_FILE.exists():
    proj = load_projection(PROJ_FILE)

else:
    proj = pd.DataFrame()

YEARS = sorted(data["reference_year"].unique())
PROVINCES = sorted(data.loc[data["niveau"] == "Province", "territoire"].unique())

year = st.sidebar.selectbox("Année de référence", YEARS, index=len(YEARS) - 1)
sel_prov = st.sidebar.multiselect("Provinces / préfectures", PROVINCES, default=PROVINCES)
oms_threshold = st.sidebar.number_input(
    "Seuil indicatif de densité (médecins + infirmiers pour 10 000 hab.)",
    min_value=1.0,
    value=23.0,
    step=1.0,
    help="Valeur de référence souvent citée de l'OMS (2,3 professionnels pour 1 000 "
    "habitants). Modifiable pour tester un autre seuil, par exemple une cible nationale.",
)

if not sel_prov:
    st.warning("Sélectionnez au moins une province dans la barre latérale.")
    st.stop()

prov_all = data[(data["niveau"] == "Province") & (data["reference_year"] == year)].set_index("territoire")
p = prov_all.loc[prov_all.index.isin(sel_prov)]
reg_rows = data[(data["niveau"] == "Région") & (data["reference_year"] == year)]
reg = reg_rows.iloc[0] if len(reg_rows) else pd.Series(dtype=float)


prev_years = [y for y in YEARS if y < year]
prev_year = prev_years[-1] if prev_years else None
reg_prev_rows = data[(data["niveau"] == "Région") & (data["reference_year"] == prev_year)]
reg_prev = reg_prev_rows.iloc[0] if len(reg_prev_rows) else None

st.sidebar.caption(f"Années disponibles dans le fichier : {', '.join(map(str, YEARS))}")
if len(proj):
    st.sidebar.caption(f"Projection démographique : {proj.index.min()}–{proj.index.max()}")

# Provinces disponibles pour la projection
proj_prov = [t for t in sel_prov if t in proj.columns] if len(proj) else []


def need_setup(col: str, mode: str, improve: float):
    """Stock estimé, population de référence et cible (hab./unité) par province."""
    base = p[[col, POP]].dropna()
    if base.empty:
        return None
    reg_val = reg.get(col, np.nan) if len(reg) else np.nan
    if pd.isna(reg_val):
        reg_val = base[POP].sum() / (base[POP] / base[col]).sum()
    if mode == NEED_MODES[0]:
        target = base[col].copy()
    elif mode == NEED_MODES[1]:
        target = pd.Series(reg_val, index=base.index)
    elif mode == NEED_MODES[2]:
        target = pd.Series(base[col].min(), index=base.index)
    else:
        target = pd.Series(reg_val * (1 - improve / 100), index=base.index)
    stock = base[POP] / base[col]
    return base, stock, target


def future_pop(provs, base_pop: pd.Series, y: int) -> pd.Series:
    """Population projetée en année y, cohérente avec la population de l'année de référence.

    Si l'année de référence figure dans la projection, la population du fichier de santé
    est prolongée avec le taux de croissance projeté ; sinon on utilise directement les
    niveaux projetés.
    """
    if year in proj.index:
        return base_pop.loc[provs] * proj.loc[y, provs] / proj.loc[year, provs]
    return proj.loc[y, provs]


def need_at(col: str, mode: str, improve: float, horizon: int):
    """Tableau des besoins actuels et futurs (à l'horizon) par province."""
    setup = need_setup(col, mode, improve)
    if setup is None or horizon not in proj.index:
        return None
    base, stock, target = setup
    provs = [t for t in base.index if t in proj.columns]
    if not provs:
        return None
    base, stock, target = base.loc[provs], stock.loc[provs], target.loc[provs]
    pop_h = future_pop(provs, base[POP], horizon)
    cur = units_needed(base[POP] / target - stock)
    fut = units_needed(pop_h / target - stock)
    out = pd.DataFrame(index=pd.Index(provs, name="territoire"))
    out["Population (réf.)"] = base[POP]
    out[f"Population {horizon}"] = pop_h
    out["Croissance (%)"] = (pop_h / base[POP] - 1) * 100
    out["Ratio actuel (hab./unité)"] = base[col]
    out["Cible (hab./unité)"] = target
    out["Stock estimé"] = stock.round()
    out["Besoin actuel"] = cur
    out["Besoin lié à la croissance"] = (fut - cur).clip(lower=0)
    out[f"Besoin {horizon}"] = fut
    out[f"Ratio {horizon} sans recrutement"] = pop_h / stock
    out["Dégradation du ratio (%)"] = (pop_h / base[POP] - 1) * 100
    n_years = max(1, horizon - year)
    out["Recrutements / an"] = fut / n_years
    out[f"Besoin {horizon} / 100 000 hab."] = fut / pop_h * 100_000
    return out


def need_by_year(col: str, mode: str, improve: float):
    """Besoin additionnel (par rapport au stock actuel) pour chaque année projetée."""
    setup = need_setup(col, mode, improve)
    if setup is None:
        return None
    base, stock, target = setup
    provs = [t for t in base.index if t in proj.columns]
    if not provs:
        return None
    stock, target = stock.loc[provs], target.loc[provs]
    rows = {}
    for y in proj.index:
        rows[y] = units_needed(future_pop(provs, base[POP], y) / target - stock)
    return pd.DataFrame(rows).T


APP_DIR = Path(__file__).resolve().parent
PROJECT_DIR = APP_DIR
if not (PROJECT_DIR / "Data" / "Processed").exists() and (APP_DIR.parent / "Data" / "Processed").exists():
    PROJECT_DIR = APP_DIR.parent
BASE = PROJECT_DIR / "Data" / "Processed"
LAYER3 = BASE / "Layer3"

SPATIAL_FILE = BASE / "atrium_spatial_baseline.gpkg"

INTEGRATED_FILE = LAYER3 / "atrium_commune_integrated.csv"

ACCESSIBILITY_FILE = (
    LAYER3 / "douars_terrain_aware_accessibility.csv"
)

OPTIMAL_DIR = LAYER3 / "ProvinceOptimalSites"

OPTIMAL_GPKG = OPTIMAL_DIR / "optimal_sites_by_province.gpkg"
OPTIMAL_CSV = OPTIMAL_DIR / "optimal_sites_by_province.csv"
OPTIMAL_GAINS_CSV = OPTIMAL_DIR / "province_candidate_gains.csv"

LEGACY_GPKG = (
    LAYER3 / "Radius_Analysis" /
    "facility_location_results.gpkg"
)

MAP_CRS = "EPSG:4326"
DATA_CRS = "EPSG:26191"


PROVINCE_TRANSLATIONS = {
    "طنجة-أصيلة": "tanger-assilah",
    "طنجة - أصيلة": "tanger-assilah",
    "طنجة - اصيلة": "tanger-assilah",
    "طنجة-اصيلة": "tanger-assilah",

    "الفحص-أنجرة": "fahs-anjra",
    "فحص - انجرة": "fahs-anjra",
    "فحص-انجرة": "fahs-anjra",

    "المضيق-الفنيدق": "mdiq-fnideq",
    "المضيق - الفنيدق": "mdiq-fnideq",

    "الحسيمة": "al-hoceima",
    "العرائش": "larache",
    "العرايش": "larache",
    "تطوان": "tetouan",
    "شفشاون": "chefchaouen",
    "وزان": "ouezzane",
}

DISTANCE_COLUMNS = {
    "clinic": {
        "average": "population_weighted_network_distance_km_clinic",
        "p90": "p90_network_distance_km_clinic",
    },
    "clinic_or_doctor": {
        "average": "population_weighted_network_distance_km_clinic_or_doctor",
        "p90": "p90_network_distance_km_clinic_or_doctor",
    },
    "doctor": {
        "average": "population_weighted_network_distance_km_doctor",
        "p90": "p90_network_distance_km_doctor",
    },
    "hospital": {
        "average": "population_weighted_network_distance_km_hospital",
        "p90": "p90_network_distance_km_hospital",
    },
}

DESTINATION_LABELS = {
    "clinic": "Centres de santé / cliniques",
    "clinic_or_doctor": "Centres de santé ou médecins",
    "doctor": "Médecins",
    "hospital": "Hôpitaux",
}


def normalize_text(value):
    if pd.isna(value):
        return ""

    return re.sub(
        r"\s+",
        " ",
        str(value).strip(),
    )


def normalize_name(value):
    return normalize_text(value).lower()


def normalize_code(value):
    if pd.isna(value):
        return None

    value = str(value).strip()

    if value.endswith(".0"):
        value = value[:-2]

    return value


def canonical_province(value):
    value = normalize_text(value)

    if value in PROVINCE_TRANSLATIONS:
        return PROVINCE_TRANSLATIONS[value]

    normalized = normalize_name(value)

    aliases = {
        "al hoceima": "al-hoceima",
        "al-hoceima": "al-hoceima",
        "larache": "larache",
        "tetouan": "tetouan",
        "chefchaouen": "chefchaouen",
        "ouezzane": "ouezzane",
        "ouazzane": "ouezzane",
        "tanger-assilah": "tanger-assilah",
        "tanger assilah": "tanger-assilah",
        "fahs-anjra": "fahs-anjra",
        "fahs anjra": "fahs-anjra",
        "mdiq-fnideq": "mdiq-fnideq",
        "mdiq fnideq": "mdiq-fnideq",
    }

    return aliases.get(normalized, normalized)


def find_column(df, candidates):
    if df is None or df.empty:
        return None

    lookup = {
        str(col).strip().lower(): col
        for col in df.columns
    }

    for candidate in candidates:
        key = candidate.strip().lower()

        if key in lookup:
            return lookup[key]

    return None


def numeric_column(df, column):
    if column not in df.columns:
        return pd.Series(np.nan, index=df.index)

    return pd.to_numeric(
        df[column],
        errors="coerce",
    )


def fmt_spatial(value, decimals=1):
    if value is None or pd.isna(value):
        return "N/D"

    return f"{value:,.{decimals}f}"


def safe_read_csv(path):
    if not path.exists():
        return pd.DataFrame()

    try:
        df = pd.read_csv(
            path,
            low_memory=False,
        )

        df.columns = [
            str(col).strip()
            for col in df.columns
        ]

        return df

    except Exception as exc:
        st.warning(
            f"Impossible de lire {path.name} : {exc}"
        )

        return pd.DataFrame()


def safe_html(value):
    return html.escape(str(value))


def valid_geometry(gdf):
    return (
        gdf.geometry.notna()
        & ~gdf.geometry.is_empty
    )


@st.cache_data(show_spinner="Chargement de la base de données géographiques…")
def load_spatial_data(path):

    path = Path(path)

    if not path.exists():
        raise FileNotFoundError(path)

    origins = gpd.read_file(
        path,
        layer="population_origins_all",
    )

    healthcare = gpd.read_file(
        path,
        layer="healthcare_destinations",
    )

    communes = gpd.read_file(
        path,
        layer="communes_reference",
    )

    frames = [
        origins,
        healthcare,
        communes,
    ]

    for frame in frames:

        if frame.crs is None:
            frame.set_crs(
                DATA_CRS,
                inplace=True,
            )

        frame.to_crs(
            MAP_CRS,
            inplace=True,
        )

    return origins, healthcare, communes


@st.cache_data(show_spinner="Chargement des sites hypothétiques optimaux…")
def load_optimal_sites(gpkg_path, csv_path):

    gpkg_path = Path(gpkg_path)
    csv_path = Path(csv_path)

    if not gpkg_path.exists():
        return gpd.GeoDataFrame(
            geometry=[],
            crs=MAP_CRS,
        )

    layers = gpd.list_layers(gpkg_path)

    if layers.empty:
        return gpd.GeoDataFrame(
            geometry=[],
            crs=MAP_CRS,
        )

    layer_names = layers["name"].astype(str).tolist()

    preferred = [
        name for name in layer_names
        if "optimal" in name.lower()
        or "site" in name.lower()
    ]

    layer_name = (
        preferred[0]
        if preferred
        else layer_names[0]
    )

    sites = gpd.read_file(
        gpkg_path,
        layer=layer_name,
    )

    if sites.crs is None:
        sites = sites.set_crs(DATA_CRS)

    sites = sites.to_crs(MAP_CRS)

    attributes = safe_read_csv(csv_path)

    join_keys = [
        col for col in ["douar_code", "radius_km"]
        if col in sites.columns
        and col in attributes.columns
    ]

    if (
        not attributes.empty
        and len(join_keys) == 2
    ):

        sites["_code"] = (
            sites["douar_code"].apply(normalize_code)
        )

        attributes["_code"] = (
            attributes["douar_code"].apply(normalize_code)
        )

        sites["_radius"] = pd.to_numeric(
            sites["radius_km"],
            errors="coerce",
        )

        attributes["_radius"] = pd.to_numeric(
            attributes["radius_km"],
            errors="coerce",
        )

        missing_attributes = [
            col for col in attributes.columns
            if col not in sites.columns
            and col not in ["_code", "_radius"]
        ]

        if missing_attributes:

            sites = sites.merge(
                attributes[
                    ["_code", "_radius"] + missing_attributes
                ],
                on=["_code", "_radius"],
                how="left",
            )

        sites.drop(
            columns=["_code", "_radius"],
            errors="ignore",
            inplace=True,
        )

    if "province" in sites.columns:
        sites["_province_key"] = (
            sites["province"].apply(canonical_province)
        )
    else:
        sites["_province_key"] = ""

    if "radius_km" in sites.columns:
        sites["radius_km"] = pd.to_numeric(
            sites["radius_km"],
            errors="coerce",
        )

    return sites


@st.cache_data(show_spinner=False)
def load_legacy_sites(path):

    path = Path(path)

    if not path.exists():
        return gpd.GeoDataFrame(
            geometry=[],
            crs=MAP_CRS,
        )

    try:

        layers = gpd.list_layers(path)

        if "selected_candidate_sites" in layers["name"].values:
            layer_name = "selected_candidate_sites"
        else:
            layer_name = layers.iloc[0]["name"]

        sites = gpd.read_file(
            path,
            layer=layer_name,
        )

        if sites.crs is None:
            sites = sites.set_crs(DATA_CRS)

        sites = sites.to_crs(MAP_CRS)

        if "province_osm" in sites.columns:
            sites["_province_key"] = (
                sites["province_osm"].apply(canonical_province)
            )
        else:
            sites["_province_key"] = ""

        return sites

    except Exception:
        return gpd.GeoDataFrame(
            geometry=[],
            crs=MAP_CRS,
        )


@st.cache_data(show_spinner="Chargement des jeux de données analytiques…")
def load_analytical_data(
    integrated_path,
    accessibility_path,
):

    integrated = safe_read_csv(
        Path(integrated_path)
    )

    accessibility = safe_read_csv(
        Path(accessibility_path)
    )

    return integrated, accessibility


try:

    origins, healthcare, communes = load_spatial_data(
        SPATIAL_FILE
    )

    integrated, accessibility = load_analytical_data(
        INTEGRATED_FILE,
        ACCESSIBILITY_FILE,
    )

    optimal_sites = load_optimal_sites(
        OPTIMAL_GPKG,
        OPTIMAL_CSV,
    )

    legacy_sites = load_legacy_sites(
        LEGACY_GPKG
    )

except Exception as exc:

    st.error(
        f"Erreur critique lors du chargement des données : {exc}"
    )

    st.stop()


if integrated.empty:
    st.error(
        "Le jeu de données intégré des communes est vide."
    )
    st.stop()


# ============================================================
# 6. DATA PREPARATION AND JOINING
# ============================================================

integrated = integrated.copy()
communes = communes.copy()

integrated["_province_key"] = (
    integrated["province"].apply(canonical_province)
    if "province" in integrated.columns
    else ""
)

integrated["_commune_key"] = (
    integrated["commune"].apply(normalize_name)
    if "commune" in integrated.columns
    else ""
)

communes["_province_key"] = (
    communes["province_osm"].apply(canonical_province)
    if "province_osm" in communes.columns
    else ""
)

communes["_commune_key"] = (
    communes["name"]
    .apply(
        lambda x: normalize_name(
            re.findall(r"[\u0600-\u06FF]+", str(x))[-1]
            if re.findall(r"[\u0600-\u06FF]+", str(x))
            else x
        )
    )
)

integrated = integrated.drop_duplicates(
    subset=["_province_key", "_commune_key"]
)

communes["_commune_id"] = np.arange(len(communes))

map_communes = communes.merge(
    integrated,
    on=["_province_key", "_commune_key"],
    how="left",
    suffixes=("", "_data"),
)

origins = origins.copy()
healthcare = healthcare.copy()

population_col = find_column(
    origins,
    ["population", "population_clean"],
)

if population_col:
    origins["_population"] = pd.to_numeric(
        origins[population_col],
        errors="coerce",
    )
else:
    origins["_population"] = np.nan


origins["_province_key"] = (
    origins["province_osm"].apply(canonical_province)
    if "province_osm" in origins.columns
    else ""
)

healthcare["_province_key"] = (
    healthcare["province_osm"].apply(canonical_province)
    if "province_osm" in healthcare.columns
    else ""
)

if "facility_category" not in healthcare.columns:
    healthcare["facility_category"] = "Other"

healthcare["facility_category"] = (
    healthcare["facility_category"]
    .fillna("Other")
    .astype(str)
)


# Initialize the fields used by the map.
map_communes["map_population"] = np.nan
map_communes["map_douars"] = np.nan

# Give every origin a unique identifier.
origins["_origin_id"] = np.arange(len(origins))

# Create a stable douar identifier.
douar_code_col = find_column(
    origins,
    ["douar_code", "code_douar", "id_douar"],
)

if douar_code_col:

    origins["_douar_id"] = (
        origins[douar_code_col].apply(normalize_code)
    )

    # If a douar code is missing, retain the origin as
    # an individual record instead of losing it.
    missing_code = origins["_douar_id"].isna()

    origins.loc[missing_code, "_douar_id"] = (
        origins.loc[missing_code, "_origin_id"].astype(str)
    )

else:

    origins["_douar_id"] = (
        origins["_origin_id"].astype(str)
    )


# Keep only valid commune polygons and valid origin geometries.
spatial_communes = map_communes[
    valid_geometry(map_communes)
][["_commune_id", "geometry"]].copy()

spatial_origins = origins[
    valid_geometry(origins)
].copy()

if not spatial_origins.empty and not spatial_communes.empty:

    try:

        # First attempt: assign each douar point to the
        # commune polygon containing it.
        spatial_assignment = gpd.sjoin(
            spatial_origins[
                ["_origin_id", "_population", "_douar_id", "geometry"]
            ],
            spatial_communes,
            how="left",
            predicate="within",
        )

        # Some points may lie exactly on a commune boundary.
        # Try intersects for those still unmatched.
        unmatched_ids = spatial_assignment.loc[
            spatial_assignment["_commune_id"].isna(),
            "_origin_id",
        ].unique()

        if len(unmatched_ids) > 0:

            unmatched_origins = spatial_origins[
                spatial_origins["_origin_id"].isin(unmatched_ids)
            ][
                ["_origin_id", "_population", "_douar_id", "geometry"]
            ].copy()

            boundary_assignment = gpd.sjoin(
                unmatched_origins,
                spatial_communes,
                how="inner",
                predicate="intersects",
            )

            # If a point intersects multiple polygons, retain
            # only one assignment to avoid double counting.
            boundary_assignment = (
                boundary_assignment
                .drop_duplicates(subset="_origin_id")
            )

            spatial_assignment = spatial_assignment[
                spatial_assignment["_commune_id"].notna()
            ]

            spatial_assignment = pd.concat(
                [
                    spatial_assignment,
                    boundary_assignment,
                ],
                ignore_index=True,
            )

        # Keep only successfully assigned origins.
        spatial_assignment = spatial_assignment.dropna(
            subset=["_commune_id"]
        )

        spatial_assignment["_commune_id"] = (
            spatial_assignment["_commune_id"].astype(int)
        )

        # Aggregate population and distinct douars by commune.
        spatial_summary = (
            spatial_assignment
            .groupby("_commune_id")
            .agg(
                map_population=(
                    "_population",
                    lambda values: values.sum(min_count=1),
                ),
                map_douars=(
                    "_douar_id",
                    "nunique",
                ),
            )
            .reset_index()
        )

        # Map the spatial results back to commune polygons.
        population_lookup = spatial_summary.set_index(
            "_commune_id"
        )["map_population"]

        douar_lookup = spatial_summary.set_index(
            "_commune_id"
        )["map_douars"]

        map_communes["map_population"] = (
            map_communes["_commune_id"].map(population_lookup)
        )

        map_communes["map_douars"] = (
            map_communes["_commune_id"].map(douar_lookup)
        )

        # Diagnostics.
        assigned_count = spatial_assignment["_origin_id"].nunique()
        unassigned_count = (
            len(spatial_origins) - assigned_count
        )

        st.sidebar.caption(
            f"Douars rattachés spatialement à une commune : {assigned_count:,}"
        )

        if unassigned_count > 0:
            st.sidebar.warning(
                f"{unassigned_count:,} douars n’ont pas pu "
                "être rattachés à un polygone communal."
            )

    except Exception as exc:

        st.warning(
            "L’agrégation spatiale par commune a échoué. "
            f"Details: {exc}"
        )

else:

    st.warning(
        "La population communale et le nombre de douars n’ont pas pu être "
        "calculés, car les polygones communaux ou les géométries des douars "
        "valides sont manquants."
    )


map_communes["map_commune_name"] = (
    map_communes["name"]
)


st.sidebar.title("Clarion")

st.sidebar.caption(
    "Accessibilité aux soins et disparités territoriales"
)

province_options = sorted(
    set(
        communes["_province_key"]
        .dropna()
        .astype(str)
    ) - {""}
)

selected_provinces = st.sidebar.multiselect(
    "Provinces et préfectures",
    options=province_options,
    default=province_options,
)

category_options = sorted(
    healthcare["facility_category"]
    .dropna()
    .unique()
    .tolist()
)

selected_categories = st.sidebar.multiselect(
    "Types d’établissements de santé",
    options=category_options,
    default=category_options,
)

st.sidebar.divider()

show_boundaries = st.sidebar.checkbox(
    "Afficher les limites des communes",
    value=True,
)

show_douars = st.sidebar.checkbox(
    "Afficher les douars ruraux",
    value=True,
)

show_facilities = st.sidebar.checkbox(
    "Afficher les établissements de santé existants",
    value=True,
)

show_optimal_sites = st.sidebar.checkbox(
    "Afficher les sites hypothétiques optimisés par province",
    value=True,
)

show_legacy_sites = st.sidebar.checkbox(
    "Afficher les sites hypothétiques à l’échelle régionale (radius.py)",
    value=False,
)

radius_choice = st.sidebar.selectbox(
    "Rayon d’optimisation",
    options=["5 km", "10 km", "15 km", "20 km", "Tous les scénarios"],
    index=1,
)

if radius_choice == "Tous les scénarios":
    selected_radius = None
else:
    selected_radius = int(radius_choice.split()[0])


communes_f = communes.copy()
map_communes_f = map_communes.copy()
origins_f = origins.copy()
healthcare_f = healthcare.copy()

if selected_provinces:

    communes_f = communes_f[
        communes_f["_province_key"].isin(selected_provinces)
    ]

    map_communes_f = map_communes_f[
        map_communes_f["_province_key"].isin(selected_provinces)
    ]

    origins_f = origins_f[
        origins_f["_province_key"].isin(selected_provinces)
    ]

    healthcare_f = healthcare_f[
        healthcare_f["_province_key"].isin(selected_provinces)
    ]

if selected_categories:

    healthcare_f = healthcare_f[
        healthcare_f["facility_category"].isin(selected_categories)
    ]


st.title("Ressources sanitaires et besoins territoriaux")
st.subheader("Besoins actuels et futurs en ressources de santé – Région Tanger-Tétouan-Al Hoceima")
st.caption(
    f"Année de référence : **{year}** · {len(p)} province(s)/préfecture(s) analysée(s). "
    "Tous les ratios sont des « habitants par unité » : **plus la valeur est faible, meilleure est l'offre**."
)


# ============================================================
# INDICATEURS REGIONAUX — KPI PRINCIPAUX
# ============================================================

m1, m2, m3, m4, m5 = st.columns(5)


def kpi(col_widget, title, col, inverse=True, is_pop=False):
    val = reg.get(col, np.nan)
    delta = None

    if reg_prev is not None and pd.notna(val) and pd.notna(reg_prev.get(col, np.nan)):
        delta = f"{(val / reg_prev[col] - 1) * 100:+.1f} % vs {prev_year}"

    col_widget.metric(
        title,
        fmt(val),
        delta=delta,
        delta_color="off" if is_pop else ("inverse" if inverse else "normal"),
    )


kpi(m1, "Population régionale", POP, is_pop=True)

taux_urb = (
    reg.get(POP_U, np.nan) / reg.get(POP, np.nan) * 100
    if len(reg) else np.nan
)
m2.metric(
    "Taux d'urbanisation",
    f"{taux_urb:.1f} %" if pd.notna(taux_urb) else "n.d."
)

kpi(m3, "Hab. par médecin (Public + Privé)",
    "Ratio Habitants par medecin (Public + Privé)")

kpi(m4, "Hab. par lit hospitalier",
    "Ratio Habitants par lit hospitalier (Public + Privé)")

kpi(m5, "Hab. par ESSP",
    "Ratio Habitants par ESSP (Total)")


tabs = st.tabs(
    [
        "Vue d'ensemble",
        "Évolution",
        "Disparités",
        "Urbain / Rural",
        "Hôpital & plateau technique",
        "Priorités (indice)",
        "Besoins actuels & futurs",
        "Accessibilité territoriale",
        "Ressources sanitaires",
        "Carte des sites optimaux",
        "Optimisation — résultats",
        "Données",
    ]
)

(tab_accessibility, tab_resources, tab_map, tab_optimization) = tabs[7:11]

with tabs[6]:
    st.markdown("### Besoin actuel et besoin futur par province")
    st.caption(
        "Le **besoin actuel** est l'écart entre le stock estimé de l'année de référence et la cible choisie. "
        "Le **besoin futur** ajoute l'effet de la croissance démographique projetée : "
        "besoin à l'horizon = population projetée ÷ cible − stock actuel. La population de l'année de référence "
        "est prolongée avec les taux de croissance du fichier de projection."
    )

    c_a, c_b, c_c = st.columns(3)
    need_col = c_a.selectbox("Ressource analysée", DEFICIT_COLS, index=DEFICIT_COLS.index(MED),
                             format_func=label, key="need_col")
    mode = c_b.radio("Cible à atteindre", NEED_MODES, key="need_mode")
    improve = 0.0
    if mode == NEED_MODES[3]:
        improve = c_c.slider("Amélioration du ratio régional (%)", 0, 50, 10, step=5, key="need_improve")
    else:
        c_c.markdown("&nbsp;")

    if len(proj) == 0:
        st.info("Fichier `proj_dem_2024_2030.xlsx` introuvable : placez-le à côté de `app.py` "
                "ou chargez-le depuis la barre latérale pour afficher les besoins futurs.")
    future_years = [y for y in proj.index if y > year] if len(proj) else []
    horizon = None
    if future_years:
        horizon = st.select_slider("Horizon de projection", options=future_years,
                                   value=future_years[-1], key="horizon")

    unit = unit_name(need_col)

    # ---------------- A. BESOIN ACTUEL ----------------
    st.markdown(f"#### A. Besoin actuel en {unit.lower()} ({year})")
    setup = need_setup(need_col, mode, improve)
    if setup is None:
        st.info("Pas de données pour cette ressource et cette année.")
    else:
        base, stock, target = setup
        cur_df = pd.DataFrame(
            {
                "Population": base[POP],
                "Ratio actuel": base[need_col],
                "Cible": target,
                "Stock estimé": stock.round(),
                "Stock requis": np.ceil(base[POP] / target - 1e-6),
            }
        )
        cur_df["Besoin actuel"] = units_needed(base[POP] / target - stock)
        cur_df["Excédent"] = np.floor(np.clip(stock - base[POP] / target, 0, None) + 1e-6)
        cur_df["Besoin / 100 000 hab."] = cur_df["Besoin actuel"] / cur_df["Population"] * 100_000
        cur_df = cur_df.sort_values("Besoin actuel", ascending=False)

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Stock estimé (sélection)", fmt(cur_df["Stock estimé"].sum()))
        k2.metric("Besoin actuel total", fmt(cur_df["Besoin actuel"].sum()))
        k3.metric("Provinces sous la cible", f"{(cur_df['Besoin actuel'] > 0).sum()} / {len(cur_df)}")
        k4.metric("Cible moyenne (hab./unité)", fmt(cur_df["Cible"].mean()))

        fig = px.bar(cur_df.reset_index(), x="territoire", y="Besoin actuel",
                     color="Besoin / 100 000 hab.", color_continuous_scale="Reds", text="Besoin actuel")
        fig.update_traces(texttemplate="%{text:,.0f}", textposition="outside")
        fig.update_layout(height=400, xaxis_title=None, yaxis_title=f"{unit} manquants")
        st.plotly_chart(fig, width="stretch")

        pts = []
        tot_need, tot_stock = cur_df["Besoin actuel"].sum(), cur_df["Stock estimé"].sum()
        if tot_need > 0:
            top = cur_df["Besoin actuel"].nlargest(min(2, (cur_df["Besoin actuel"] > 0).sum()))
            pts.append(
                f"Avec la cible « {mode.lower()} », il manque **{fmt(tot_need)} {unit.lower()}(s)** au total, soit "
                f"**{tot_need / tot_stock * 100:.0f} %** du stock estimé ({fmt(tot_stock)}). "
                f"{names(top.index)} concentre(nt) {top.sum() / tot_need * 100:.0f} % du besoin en valeur absolue."
            )
            pc = cur_df["Besoin / 100 000 hab."].sort_values(ascending=False)
            pts.append(
                f"Rapporté à la population, c'est **{pc.index[0]}** qui est le plus en tension "
                f"({fmt(pc.iloc[0])} manquants pour 100 000 hab.), contre {fmt(pc.iloc[-1])} à {pc.index[-1]}."
                + (" Le classement diffère donc entre valeur absolue et besoin relatif : "
                   "les grandes provinces pèsent davantage en volume, les petites en intensité."
                   if pc.index[0] != cur_df.index[0] else "")
            )
            need_share_pop = cur_df.loc[cur_df["Besoin actuel"] > 0, "Population"].sum() / cur_df["Population"].sum() * 100
            pts.append(f"Les provinces sous la cible regroupent **{need_share_pop:.0f} %** de la population analysée.")
        elif mode == NEED_MODES[0]:
            pts.append("Avec le maintien du ratio actuel, il n'y a par construction aucun retard à combler : "
                       "le besoin n'apparaîtra que dans la section C, sous l'effet de la croissance démographique.")
        else:
            pts.append("Aucune province n'est en dessous de la cible choisie : le besoin actuel est nul.")
        exc = cur_df[cur_df["Excédent"] > 0]
        if len(exc):
            pts.append(
                f"{names(exc.index)} dépasse(nt) la cible (excédent cumulé de {fmt(exc['Excédent'].sum())}), "
                "mais cet excédent ne se transfère pas mécaniquement vers les provinces déficitaires."
            )
        spread = cur_df["Ratio actuel"].max() / cur_df["Ratio actuel"].min()
        pts.append(
            f"Écart de ratio entre provinces extrêmes : ×{spread:.1f} "
            f"({fmt(cur_df['Ratio actuel'].min())} à {fmt(cur_df['Ratio actuel'].max())} hab./unité)."
        )
        st.markdown("**Carte du besoin actuel**")
        province_map(cur_df["Besoin actuel"], f"Besoin actuel en {unit.lower()}", scale="Reds",
                     size=cur_df["Population"], key="map_need_now")
        analysis(pts)

        with st.expander("Détail chiffré du besoin actuel"):
            st.dataframe(
                cur_df.style.format("{:,.0f}"),
                width="stretch",
            )

    # ---------------- B. PROJECTION DÉMOGRAPHIQUE ----------------
    if len(proj) and proj_prov and horizon is not None:
        st.divider()
        st.markdown(f"#### B. Projection démographique {proj.index.min()}–{proj.index.max()}")
        pp = proj[proj_prov]
        y0, y1 = int(pp.index.min()), int(horizon)
        tot = pp.sum(axis=1)

        long = pp.loc[:y1].reset_index().melt(id_vars="Année", var_name="Territoire", value_name="Population")
        fig = px.bar(long, x="Année", y="Population", color="Territoire", barmode="stack")
        fig.update_xaxes(tickvals=list(pp.loc[:y1].index))
        fig.update_layout(height=420, legend_title=None)
        st.plotly_chart(fig, width="stretch")

        n = y1 - y0
        grow_abs = pp.loc[y1] - pp.loc[y0]
        grow_pct = (pp.loc[y1] / pp.loc[y0] - 1) * 100
        cagr = ((pp.loc[y1] / pp.loc[y0]) ** (1 / n) - 1) * 100 if n > 0 else grow_pct * 0
        yearly = tot.loc[:y1].pct_change().dropna() * 100
        pts = [
            f"La population des provinces sélectionnées passe de **{fmt(tot.loc[y0])}** ({y0}) à "
            f"**{fmt(tot.loc[y1])}** ({y1}) : **{fmt(tot.loc[y1] - tot.loc[y0])} habitants supplémentaires** "
            f"(+{(tot.loc[y1] / tot.loc[y0] - 1) * 100:.1f} %, soit {((tot.loc[y1] / tot.loc[y0]) ** (1 / n) - 1) * 100:.2f} % par an)."
            if n > 0 else None,
        ]
        if len(yearly) >= 2:
            pts.append(
                f"Le rythme de croissance annuel passe de {yearly.iloc[0]:.2f} % en {yearly.index[0]} à "
                f"{yearly.iloc[-1]:.2f} % en {yearly.index[-1]} : "
                + ("la croissance ralentit." if yearly.iloc[-1] < yearly.iloc[0] - 0.005
                   else "la croissance s'accélère." if yearly.iloc[-1] > yearly.iloc[0] + 0.005
                   else "la croissance reste stable.")
            )
        if n > 0 and grow_abs.sum() > 0:
            contrib = (grow_abs / grow_abs.sum() * 100).sort_values(ascending=False)
            pts.append(
                f"{contrib.index[0]} apporte à lui seul {contrib.iloc[0]:.0f} % de la croissance démographique "
                f"({fmt(grow_abs[contrib.index[0]])} hab.), suivi de {contrib.index[1]} ({contrib.iloc[1]:.0f} %)."
                if len(contrib) > 1 else None
            )
            w0, w1 = pp.loc[y0] / tot.loc[y0] * 100, pp.loc[y1] / tot.loc[y1] * 100
            shift = (w1 - w0).sort_values()
            if shift.abs().max() < 0.05:
                pts.append(
                    f"La répartition de la population entre provinces reste quasi inchangée : le poids relatif de chaque "
                    f"territoire varie de {shift.abs().max():.3f} point au maximum entre {y0} et {y1}. "
                    "L'augmentation des besoins vient donc de la croissance d'ensemble, non d'un déplacement du poids démographique."
                )
            else:
                pts.append(
                    f"Le poids relatif des territoires évolue : gain maximal pour {shift.index[-1]} "
                    f"({shift.iloc[-1]:+.2f} pt), recul maximal pour {shift.index[0]} ({shift.iloc[0]:+.2f} pt)."
                )
        if n > 0:
            st.markdown("**Carte de la croissance démographique (habitants supplémentaires)**")
            province_map(grow_abs, f"Habitants supplémentaires {y0}–{y1}", scale="Blues",
                         decimals=0, key="map_pop_growth")
        analysis(pts)

        if n > 0:
            st.markdown("**Rythme de croissance par province (taux annuel moyen)**")
            gdf = pd.DataFrame({"Croissance annuelle moyenne (%)": cagr, "Habitants supplémentaires": grow_abs,
                                "Croissance totale (%)": grow_pct}).sort_values(
                "Croissance annuelle moyenne (%)", ascending=False)
            gdf.index.name = "Territoire"
            fig = px.bar(gdf.reset_index(), x="Territoire", y="Croissance annuelle moyenne (%)",
                         text="Croissance annuelle moyenne (%)", hover_data=["Habitants supplémentaires"])
            fig.update_traces(texttemplate="%{text:.2f} %", textposition="outside")
            reg_cagr = ((tot.loc[y1] / tot.loc[y0]) ** (1 / n) - 1) * 100
            fig.add_hline(y=reg_cagr, line_dash="dash", line_color="black",
                          annotation_text=f"Ensemble : {reg_cagr:.2f} %")
            fig.update_layout(height=380, xaxis_title=None)
            st.plotly_chart(fig, width="stretch")
            above = gdf[gdf["Croissance annuelle moyenne (%)"] > reg_cagr + 0.005]
            amp = gdf["Croissance annuelle moyenne (%)"].max() - gdf["Croissance annuelle moyenne (%)"].min()
            if amp < 0.02:
                pts = [
                    f"Toutes les provinces croissent au même rythme dans la projection : {gdf.iloc[0, 0]:.2f} %/an "
                    f"(amplitude de {amp:.3f} point). Le rang des provinces ne dépend donc que de leur taille de départ.",
                ]
            else:
                pts = [
                    f"Croissance annuelle la plus rapide : **{gdf.index[0]}** ({gdf.iloc[0, 0]:.2f} %/an), "
                    f"la plus lente : **{gdf.index[-1]}** ({gdf.iloc[-1, 0]:.2f} %/an)"
                    + (f", soit un rapport de ×{gdf.iloc[0, 0] / gdf.iloc[-1, 0]:.1f}." if gdf.iloc[-1, 0] > 0 else "."),
                    f"{len(above)} province(s) croissent plus vite que l'ensemble ({reg_cagr:.2f} %/an) : "
                    f"{names(above.index) if len(above) else 'aucune'}.",
                ]
            pts.append(
                f"Le plus gros volume d'habitants supplémentaires est à {gdf['Habitants supplémentaires'].idxmax()} "
                f"({fmt(gdf['Habitants supplémentaires'].max())}, soit {gdf['Habitants supplémentaires'].max() / gdf['Habitants supplémentaires'].sum() * 100:.0f} % "
                f"du total) et le plus faible à {gdf['Habitants supplémentaires'].idxmin()} ({fmt(gdf['Habitants supplémentaires'].min())}) : "
                "c'est le volume qui détermine le besoin en équipements et en personnel."
            )
            analysis(pts)

    # ---------------- C. BESOIN FUTUR ----------------
    if horizon is not None and setup is not None:
        nd = need_at(need_col, mode, improve, horizon)
        if nd is not None:
            st.divider()
            st.markdown(f"#### C. Besoin futur en {unit.lower()} à l'horizon {horizon}")
            nd = nd.sort_values(f"Besoin {horizon}", ascending=False)
            fut_col = f"Besoin {horizon}"

            k1, k2, k3, k4 = st.columns(4)
            k1.metric("Besoin actuel", fmt(nd["Besoin actuel"].sum()))
            k2.metric(f"Besoin {horizon}", fmt(nd[fut_col].sum()),
                      delta=f"+{fmt(nd[fut_col].sum() - nd['Besoin actuel'].sum())} liés à la croissance",
                      delta_color="off")
            k3.metric("Recrutements / an", fmt(nd["Recrutements / an"].sum()))
            k4.metric("Stock estimé (réf.)", fmt(nd["Stock estimé"].sum()))

            stack = nd[["Besoin actuel", "Besoin lié à la croissance"]].reset_index().melt(
                id_vars="territoire", var_name="Composante", value_name="Unités")
            fig = px.bar(stack, x="territoire", y="Unités", color="Composante", barmode="stack",
                         color_discrete_map={"Besoin actuel": "#d62728", "Besoin lié à la croissance": "#ff7f0e"})
            fig.update_layout(height=420, xaxis_title=None, legend_title=None,
                              yaxis_title=f"{unit} supplémentaires à l'horizon {horizon}")
            st.plotly_chart(fig, width="stretch")

            tot_cur, tot_fut = nd["Besoin actuel"].sum(), nd[fut_col].sum()
            tot_gro = nd["Besoin lié à la croissance"].sum()
            pts = []
            pts.append(
                f"Pour atteindre la cible « {mode.lower()} » en {horizon}, il faudra **{fmt(tot_fut)} {unit.lower()}(s)** "
                f"supplémentaires, dont {fmt(tot_cur)} pour combler le retard actuel et {fmt(tot_gro)} pour "
                f"accompagner la croissance démographique ({tot_gro / tot_fut * 100:.0f} % du total)."
                if tot_fut > 0 else
                f"À l'horizon {horizon}, aucun besoin additionnel n'apparaît avec la cible « {mode.lower()} »."
            )
            if tot_fut > 0:
                top2 = nd[fut_col].nlargest(2)
                pts.append(
                    f"Les deux premières provinces ({names(top2.index)}) représentent "
                    f"**{top2.sum() / tot_fut * 100:.0f} %** du besoin {horizon}."
                )
                grow_share = (nd["Besoin lié à la croissance"] / nd[fut_col].replace(0, np.nan) * 100).dropna()
                if len(grow_share) > 1 and grow_share.max() - grow_share.min() >= 1:
                    pts.append(
                        f"La croissance démographique pèse le plus dans le besoin de **{grow_share.idxmax()}** "
                        f"({grow_share.max():.0f} % de son besoin futur) et le moins à **{grow_share.idxmin()}** "
                        f"({grow_share.min():.0f} %)"
                        + (" : dans cette dernière, c'est surtout le retard actuel qui domine." if grow_share.min() < 50 else ".")
                    )
                elif len(grow_share):
                    pts.append(f"La croissance démographique explique {grow_share.mean():.0f} % du besoin futur dans toutes les provinces.")
                pc = nd[f"Besoin {horizon} / 100 000 hab."].sort_values(ascending=False)
                pts.append(
                    f"Besoin relatif le plus élevé : {pc.index[0]} ({fmt(pc.iloc[0])} pour 100 000 hab.), "
                    f"le plus faible : {pc.index[-1]} ({fmt(pc.iloc[-1])})."
                )
            deg = nd[f"Ratio {horizon} sans recrutement"] / nd["Ratio actuel (hab./unité)"] - 1
            pts.append(
                f"Sans aucun recrutement, le ratio moyen se dégraderait de **{deg.mean() * 100:.1f} %** d'ici {horizon} "
                f"(de {fmt(nd['Ratio actuel (hab./unité)'].mean())} à {fmt(nd[f'Ratio {horizon} sans recrutement'].mean())} "
                f"hab./unité en moyenne), avec un maximum de {deg.max() * 100:.1f} % à {deg.idxmax()}."
            )
            analysis(pts)

            st.markdown(f"**Carte du besoin {horizon}**")
            province_map(nd[fut_col], f"Besoin {horizon} en {unit.lower()}", scale="Reds",
                         size=nd[f"Population {horizon}"], key="map_need_future")

            # Évolution annuelle du besoin
            st.markdown("**Montée en charge du besoin année par année**")
            by_y = need_by_year(need_col, mode, improve)
            if by_y is not None:
                by_y = by_y.loc[[y for y in by_y.index if y >= year and y <= horizon]]
                if len(by_y):
                    by_y.index.name = "Année"
                    long = by_y.reset_index().melt(
                        id_vars="Année", var_name="Territoire", value_name="Besoin")
                    fig = px.bar(long, x="Année", y="Besoin", color="Territoire", barmode="stack")
                    fig.update_xaxes(tickvals=list(by_y.index))
                    fig.update_layout(height=400, legend_title=None,
                                      yaxis_title=f"{unit} supplémentaires (cumul vs stock actuel)")
                    st.plotly_chart(fig, width="stretch")
                    tot_y = by_y.sum(axis=1)
                    steps = tot_y.diff().dropna()
                    pts = [
                        f"Le besoin cumulé passe de {fmt(tot_y.iloc[0])} en {tot_y.index[0]} à "
                        f"**{fmt(tot_y.iloc[-1])}** en {tot_y.index[-1]}"
                        + (f", soit en moyenne **{fmt(steps.mean())} unités de plus chaque année**" if len(steps) else "")
                        + "."
                    ]
                    if len(steps) >= 2:
                        pts.append(
                            f"L'augmentation annuelle va de {fmt(steps.min())} ({steps.idxmin()}) à "
                            f"{fmt(steps.max())} ({steps.idxmax()}) : "
                            + ("la charge supplémentaire est quasi linéaire." if steps.max() / max(steps.min(), 1) < 1.25
                               else "la charge supplémentaire varie sensiblement d'une année à l'autre.")
                        )
                    last = by_y.iloc[-1].sort_values(ascending=False)
                    pts.append(
                        f"En {by_y.index[-1]}, la province la plus demandeuse est {last.index[0]} "
                        f"({fmt(last.iloc[0])}, {last.iloc[0] / max(last.sum(), 1) * 100:.0f} % du total)."
                    )
                    analysis(pts)

            with st.expander("Détail chiffré du besoin actuel et futur par province"):
                st.dataframe(nd.style.format("{:,.1f}"), width="stretch")

        # ---------------- D. SYNTHÈSE PAR RESSOURCE ----------------
        st.divider()
        st.markdown(f"#### D. Médecins, infirmiers et autres ressources : besoin actuel vs besoin {horizon}")
        res_sel = st.multiselect("Ressources à comparer", DEFICIT_COLS, default=DEFAULT_NEED_RES,
                                 format_func=label, key="need_res")
        rows = []
        details = {}
        for rc in res_sel:
            d = need_at(rc, mode, improve, horizon)
            if d is None:
                continue
            details[rc] = d
            rows.append(
                {
                    "Ressource": label(rc).replace("Hab. / ", ""),
                    "Stock estimé": d["Stock estimé"].sum(),
                    "Besoin actuel": d["Besoin actuel"].sum(),
                    "Besoin lié à la croissance": d["Besoin lié à la croissance"].sum(),
                    f"Besoin {horizon}": d[f"Besoin {horizon}"].sum(),
                    "Recrutements / an": d["Recrutements / an"].sum(),
                    "Besoin / stock (%)": d[f"Besoin {horizon}"].sum() / d["Stock estimé"].sum() * 100,
                }
            )
        if rows:
            summ = pd.DataFrame(rows).set_index("Ressource")
            st.dataframe(summ.style.format("{:,.0f}"), width="stretch")

            long = summ[["Besoin actuel", "Besoin lié à la croissance"]].reset_index().melt(
                id_vars="Ressource", var_name="Composante", value_name="Unités")
            fig = px.bar(long, x="Ressource", y="Unités", color="Composante", barmode="stack",
                         color_discrete_map={"Besoin actuel": "#d62728", "Besoin lié à la croissance": "#ff7f0e"})
            fig.update_layout(height=380, xaxis_title=None, legend_title=None)
            st.plotly_chart(fig, width="stretch")

            pts = []
            by_pct = summ["Besoin / stock (%)"].sort_values(ascending=False)
            pts.append(
                f"La ressource la plus sous tension relativement à son stock est **{by_pct.index[0]}** : "
                f"le besoin {horizon} représente {by_pct.iloc[0]:.0f} % du stock actuel "
                f"(contre {by_pct.iloc[-1]:.0f} % pour {by_pct.index[-1]})." if len(by_pct) > 1 else
                f"Pour {by_pct.index[0]}, le besoin {horizon} représente {by_pct.iloc[0]:.0f} % du stock actuel."
            )
            share_gro = (summ["Besoin lié à la croissance"] / summ[f"Besoin {horizon}"].replace(0, np.nan) * 100).dropna()
            if len(share_gro):
                pts.append(
                    "Part de la croissance démographique dans le besoin futur : "
                    + " ; ".join(f"{i} {v:.0f} %" for i, v in share_gro.items()) + "."
                )
            if MED in details and INF in details:
                m_f, i_f = details[MED][f"Besoin {horizon}"].sum(), details[INF][f"Besoin {horizon}"].sum()
                m_s, i_s = details[MED]["Stock estimé"].sum(), details[INF]["Stock estimé"].sum()
                if m_f > 0:
                    pts.append(
                        f"Pour un médecin supplémentaire, le besoin correspond à {i_f / m_f:.1f} infirmier(s) "
                        f"supplémentaire(s) ; le stock actuel est de {i_s / m_s:.1f} infirmier(s) par médecin."
                    )
            if MED in details:
                dm = details[MED]
                prov_m = dm[f"Besoin {horizon}"].sort_values(ascending=False)
                if prov_m.sum() > 0:
                    pts.append(
                        f"Médecins : les {min(3, len(prov_m))} provinces les plus demandeuses "
                        f"({names(prov_m.index[:3])}) concentrent {prov_m.iloc[:3].sum() / prov_m.sum() * 100:.0f} % du besoin {horizon}."
                    )
            if INF in details:
                di = details[INF]
                prov_i = di[f"Besoin {horizon}"].sort_values(ascending=False)
                if prov_i.sum() > 0:
                    pts.append(
                        f"Infirmiers : les {min(3, len(prov_i))} provinces les plus demandeuses "
                        f"({names(prov_i.index[:3])}) concentrent {prov_i.iloc[:3].sum() / prov_i.sum() * 100:.0f} % du besoin {horizon}."
                    )
            analysis(pts)

            if MED in details and INF in details:
                st.markdown(f"**Médecins et infirmiers : besoin actuel vs {horizon}, par province**")
                comb = pd.DataFrame(
                    {
                        "Médecins – besoin actuel": details[MED]["Besoin actuel"],
                        f"Médecins – besoin {horizon}": details[MED][f"Besoin {horizon}"],
                        "Infirmiers – besoin actuel": details[INF]["Besoin actuel"],
                        f"Infirmiers – besoin {horizon}": details[INF][f"Besoin {horizon}"],
                    }
                ).dropna(how="all")
                comb.loc["Total"] = comb.sum()
                st.dataframe(comb.style.format("{:,.0f}"), width="stretch")


with tabs[0]:
    c1, c2, c3, c4, c5 = st.columns(5)

    st.markdown("#### Densité de professionnels : médecins + infirmiers pour 10 000 habitants")
    dens_pro = (
        density(p["Ratio Habitants par medecin (Public + Privé)"]).rename("Médecins (Public + Privé)").to_frame()
    )
    dens_pro["Infirmiers (Public)"] = density(p["Ratio Habitants par infirmier (Public)"])
    dens_pro["Total"] = dens_pro.sum(axis=1, min_count=2)
    dens_pro = dens_pro.sort_values("Total")

    fig = go.Figure()
    for c, color in [("Médecins (Public + Privé)", "#1f77b4"), ("Infirmiers (Public)", "#2ca02c")]:
        fig.add_bar(x=dens_pro.index, y=dens_pro[c], name=c, marker_color=color)
    fig.add_hline(
        y=oms_threshold,
        line_dash="dash",
        line_color="crimson",
        annotation_text=f"Seuil indicatif : {oms_threshold:g}",
        annotation_position="top left",
    )
    reg_dens = np.nan
    if len(reg):
        reg_dens = density(reg["Ratio Habitants par medecin (Public + Privé)"]) + density(
            reg["Ratio Habitants par infirmier (Public)"]
        )
        fig.add_hline(
            y=reg_dens,
            line_dash="dot",
            line_color="gray",
            annotation_text=f"Moyenne régionale : {reg_dens:.1f}",
            annotation_position="bottom right",
        )
    fig.update_layout(barmode="stack", yaxis_title="Pour 10 000 habitants", height=430, legend_title=None)
    st.plotly_chart(fig, width="stretch")

    tot = dens_pro["Total"].dropna()
    pts = []
    if len(tot) >= 2:
        pop_s = p[POP].reindex(tot.index)
        pts.append(
            f"En {year}, la densité combinée médecins + infirmiers va de **{tot.min():.1f}** ({tot.idxmin()}) à "
            f"**{tot.max():.1f}** ({tot.idxmax()}) pour 10 000 hab., soit un écart de ×{tot.max() / tot.min():.1f}. "
            f"La moyenne simple des provinces est de {tot.mean():.1f} (médiane {tot.median():.1f})."
        )
        gap_thr = ((oms_threshold - tot) / 10_000 * pop_s).clip(lower=0)
        below = tot[tot < oms_threshold]
        if len(below):
            pts.append(
                f"**{len(below)} province(s) sur {len(tot)}** sont sous le seuil de {oms_threshold:g} : {names(below.index)}. "
                f"Elles regroupent {pop_s[below.index].sum() / pop_s.sum() * 100:.0f} % de la population analysée et il leur "
                f"manquerait environ **{fmt(gap_thr.sum())} professionnels** pour atteindre le seuil "
                f"(le plus grand écart : {gap_thr.idxmax()}, {fmt(gap_thr.max())})."
            )
        else:
            pts.append(f"Toutes les provinces dépassent le seuil de {oms_threshold:g} ; le plus proche du seuil est {tot.idxmin()} "
                       f"(+{(tot.min() / oms_threshold - 1) * 100:.0f} %).")
        ratio_ni = (dens_pro["Infirmiers (Public)"] / dens_pro["Médecins (Public + Privé)"]).dropna()
        if len(ratio_ni):
            pts.append(
                f"Il y a en moyenne {ratio_ni.mean():.1f} infirmier(s) public(s) par médecin ; l'équilibre est le plus "
                f"favorable à {ratio_ni.idxmax()} ({ratio_ni.max():.1f}) et le plus faible à {ratio_ni.idxmin()} ({ratio_ni.min():.1f})."
            )
        if pd.notna(reg_dens):
            above = tot[tot > reg_dens]
            pts.append(
                f"{len(above)} province(s) dépassent la moyenne régionale ({reg_dens:.1f}) : "
                f"{names(above.index) if len(above) else 'aucune'}. "
                f"Coefficient de variation entre provinces : {tot.std() / tot.mean() * 100:.0f} %."
            )
    st.markdown("**Carte de la densité de professionnels (médecins + infirmiers pour 10 000 hab.)**")
    province_map(dens_pro["Total"], "Densité médecins + infirmiers", scale="RdYlGn", size=p[POP],
                 decimals=1, key="map_density")

    analysis(pts)

    # Constats automatiques
    st.markdown("#### Constats clés")
    med = p["Ratio Habitants par medecin (Public + Privé)"].dropna()
    if len(med) >= 2:
        worst, best = med.idxmax(), med.idxmin()
        st.info(
            f"**Médecins ({year})** : de {fmt(med.min())} hab./médecin à {best} jusqu'à "
            f"{fmt(med.max())} à {worst}, soit un écart de **×{med.max() / med.min():.1f}** entre les "
            "territoires extrêmes."
        )
    lit = p["Ratio Habitants par lit hospitalier (Public + Privé)"].dropna()
    if len(lit) >= 2:
        st.info(
            f"**Lits hospitaliers** : {lit.idxmin()} est le mieux doté ({fmt(lit.min())} hab./lit) et "
            f"{lit.idxmax()} le moins bien doté ({fmt(lit.max())} hab./lit), écart de ×{lit.max() / lit.min():.1f}."
        )
    ph_r = p["Ratio Habitants par officine de pharmacie (Rural)"].dropna()
    ph_u = p["Ratio Habitants par officine de pharmacie (Urbain)"].dropna()
    if len(ph_r) and len(ph_u):
        st.info(
            f"**Pharmacie** : en moyenne, une officine dessert {fmt(ph_r.mean())} habitants en milieu rural "
            f"contre {fmt(ph_u.mean())} en milieu urbain (×{ph_r.mean() / ph_u.mean():.1f})."
        )

with tabs[1]:
    st.markdown("### Évolution temporelle")
    evo_options = [POP, POP_R, POP_U] + RATIO_COLS
    evo_col = st.selectbox("Indicateur", evo_options, index=evo_options.index("Ratio Habitants par medecin (Public + Privé)"),
                           format_func=lambda c: c if c.startswith("Population") else label(c), key="evo_col")
    territories = PROVINCES + [REGION]
    evo_sel = st.multiselect("Territoires", territories, default=[t for t in territories if t in sel_prov] + [REGION], key="evo_sel")

    evo = data[data["territoire"].isin(evo_sel)][["territoire", "reference_year", evo_col]].dropna()
    if evo.empty:
        st.info("Aucune donnée pour cette sélection.")
    else:
        is_pop = evo_col.startswith("Population")
        fig = px.line(evo, x="reference_year", y=evo_col, color="territoire", markers=True)
        for tr in fig.data:
            if tr.name == REGION:
                tr.update(line=dict(dash="dash", width=4, color="black"))
        fig.update_xaxes(tickvals=YEARS, title="Année")
        fig.update_yaxes(title=evo_col if is_pop else label(evo_col))
        fig.update_layout(height=470, legend_title=None)
        st.plotly_chart(fig, width="stretch")

        # Variation entre première et dernière année disponibles
        rows = []
        for tr, g in evo.groupby("territoire"):
            g = g.sort_values("reference_year")
            if len(g) >= 2:
                a, b = g.iloc[0], g.iloc[-1]
                nyr = int(b["reference_year"] - a["reference_year"])
                rows.append(
                    {
                        "Territoire": tr,
                        "Valeur (première année)": a[evo_col],
                        "Première année": int(a["reference_year"]),
                        "Valeur (dernière année)": b[evo_col],
                        "Dernière année": int(b["reference_year"]),
                        "Variation (%)": (b[evo_col] / a[evo_col] - 1) * 100,
                        "Variation annuelle moyenne (%)": ((b[evo_col] / a[evo_col]) ** (1 / nyr) - 1) * 100
                        if nyr > 0 and a[evo_col] > 0 and b[evo_col] > 0 else np.nan,
                    }
                )
        if rows:
            var = pd.DataFrame(rows).sort_values("Variation (%)")
            st.markdown("**Variation entre la première et la dernière année disponibles**")
            if not is_pop:
                st.caption("Pour un ratio « habitants par unité », une variation négative signifie une amélioration de l'offre.")
            st.dataframe(
                var.style.format({"Valeur (première année)": "{:,.0f}", "Valeur (dernière année)": "{:,.0f}",
                                  "Variation (%)": "{:+.1f}", "Variation annuelle moyenne (%)": "{:+.2f}"}),
                width="stretch",
                hide_index=True,
            )

            # ---- Analyse ----
            pts = []
            v_prov = var[var["Territoire"] != REGION]
            v_reg = var[var["Territoire"] == REGION]
            if is_pop:
                if len(v_prov):
                    hi, lo = v_prov.iloc[-1], v_prov.iloc[0]
                    pts.append(
                        f"La population croît le plus vite à **{hi['Territoire']}** ({hi['Variation (%)']:+.1f} % entre "
                        f"{hi['Première année']} et {hi['Dernière année']}) et le moins vite (ou recule) à "
                        f"**{lo['Territoire']}** ({lo['Variation (%)']:+.1f} %)."
                    )
                    neg = v_prov[v_prov["Variation (%)"] < 0]
                    if len(neg):
                        pts.append(f"{len(neg)} territoire(s) perdent des habitants sur la période : {names(neg['Territoire'])}.")
                if len(v_reg):
                    r = v_reg.iloc[0]
                    pts.append(
                        f"Au niveau régional : {r['Variation (%)']:+.1f} % ({r['Variation annuelle moyenne (%)']:+.2f} %/an) "
                        f"de {fmt(r['Valeur (première année)'])} à {fmt(r['Valeur (dernière année)'])} habitants."
                    )
            else:
                if len(v_prov):
                    better = v_prov[v_prov["Variation (%)"] < 0]
                    worse = v_prov[v_prov["Variation (%)"] > 0]
                    pts.append(
                        f"**{len(better)} territoire(s) améliorent** leur offre ({names(better['Territoire']) if len(better) else '—'}) "
                        f"et **{len(worse)} la dégradent** ({names(worse['Territoire']) if len(worse) else '—'})."
                    )
                    b, w = v_prov.iloc[0], v_prov.iloc[-1]
                    pts.append(
                        f"Meilleure trajectoire : **{b['Territoire']}** ({fmt(b['Valeur (première année)'])} → "
                        f"{fmt(b['Valeur (dernière année)'])}, {b['Variation (%)']:+.1f} %). "
                        f"Trajectoire la moins favorable : **{w['Territoire']}** ({fmt(w['Valeur (première année)'])} → "
                        f"{fmt(w['Valeur (dernière année)'])}, {w['Variation (%)']:+.1f} %)."
                    )
                if len(v_reg) and len(v_prov):
                    r = v_reg.iloc[0]
                    pts.append(
                        f"Au niveau régional, le ratio évolue de {r['Variation (%)']:+.1f} % "
                        f"({r['Variation annuelle moyenne (%)']:+.2f} %/an) ; "
                        f"{(v_prov['Variation (%)'] < r['Variation (%)']).sum()} province(s) progressent plus vite que la région."
                    )
                # Convergence / divergence entre provinces
                piv = evo[evo["territoire"] != REGION].pivot(index="reference_year", columns="territoire", values=evo_col)
                cv = (piv.std(axis=1) / piv.mean(axis=1) * 100)[piv.notna().sum(axis=1) >= 3]
                if len(cv) >= 2:
                    pts.append(
                        f"Dispersion entre provinces (coefficient de variation) : {cv.iloc[0]:.0f} % en {cv.index[0]} → "
                        f"{cv.iloc[-1]:.0f} % en {cv.index[-1]} : "
                        + ("les inégalités **se réduisent** (convergence)." if cv.iloc[-1] < cv.iloc[0] - 1
                           else "les inégalités **se creusent** (divergence)." if cv.iloc[-1] > cv.iloc[0] + 1
                           else "les inégalités restent stables.")
                    )
            # Plus forte variation d'une période à l'autre
            piv_all = evo.pivot(index="reference_year", columns="territoire", values=evo_col)
            ch = piv_all.pct_change(fill_method=None) * 100
            ch = ch.stack()
            if len(ch):
                (yr, tr), val = ch.abs().idxmax(), ch.loc[ch.abs().idxmax()]
                prev_idx = piv_all.index[list(piv_all.index).index(yr) - 1]
                pts.append(f"La plus forte variation entre deux années consécutives du fichier concerne **{tr}** "
                           f"({prev_idx} → {yr}) : {val:+.1f} %.")
            analysis(pts)

            st.markdown("**Carte de la variation par province**")
            v_map = v_prov.set_index("Territoire")["Variation (%)"]
            province_map(v_map, f"Variation de « {evo_col if is_pop else label(evo_col)} » (%)",
                         scale="Blues" if is_pop else "RdYlGn_r", decimals=1, key="map_evolution")

with tabs[2]:
    st.markdown("### Disparités inter-provinciales")
    col_sel = st.selectbox(
        "Indicateur à comparer",
        RATIO_COLS,
        index=RATIO_COLS.index("Ratio Habitants par medecin (Public + Privé)"),
        format_func=label,
        key="disp_col",
    )
    s = p[col_sel].dropna().sort_values()
    if s.empty:
        st.info("Pas de données pour cet indicateur et cette année.")
    else:
        left, right = st.columns([3, 2])
        with left:
            fig = px.bar(s.reset_index(), x="territoire", y=col_sel, color=col_sel,
                         color_continuous_scale="RdYlGn_r", text=col_sel)
            fig.update_traces(texttemplate="%{text:,.0f}", textposition="outside")
            if pd.notna(reg.get(col_sel, np.nan)):
                fig.add_hline(y=reg[col_sel], line_dash="dash", line_color="black",
                              annotation_text=f"Région : {fmt(reg[col_sel])}")
            fig.update_layout(height=430, coloraxis_showscale=False, xaxis_title=None, yaxis_title=label(col_sel))
            st.plotly_chart(fig, width="stretch")
        with right:
            st.markdown("**Mesures d'inégalité**")
            m = pd.Series(
                {
                    "Moyenne provinciale": s.mean(),
                    "Médiane": s.median(),
                    "Écart-type": s.std(),
                    "Coefficient de variation (%)": s.std() / s.mean() * 100,
                    "Ratio max / min": s.max() / s.min(),
                    "Meilleur territoire": s.idxmin(),
                    "Moins bien doté": s.idxmax(),
                }
            )
            out = {}
            for k, v in m.items():
                out[k] = v if isinstance(v, str) else fmt(v, 1)
            st.table(pd.Series(out, name="Valeur"))
            if pd.notna(reg.get(col_sel, np.nan)):
                gap = (s / reg[col_sel] - 1) * 100
                st.markdown("**Écart à la moyenne régionale (%)**")
                st.dataframe(
                    gap.rename("Écart (%)").to_frame().style.format("{:+.0f}").background_gradient(
                        cmap="RdYlGn_r", vmin=-100, vmax=100
                    ),
                    width="stretch",
                )

        # ---- Analyse ----
        pts = []
        cvv = s.std() / s.mean() * 100
        pts.append(
            f"En {year}, {label(col_sel)} varie de **{fmt(s.min())}** ({s.idxmin()}) à **{fmt(s.max())}** ({s.idxmax()}) : "
            f"écart de ×{s.max() / s.min():.1f} et coefficient de variation de {cvv:.0f} % "
            f"({'forte' if cvv > 50 else 'sensible' if cvv > 25 else 'modérée'} hétérogénéité). "
            f"La médiane ({fmt(s.median())}) est {'inférieure' if s.median() < s.mean() else 'supérieure'} à la moyenne "
            f"({fmt(s.mean())}), signe d'une distribution tirée par {'quelques provinces très bien dotées' if s.median() > s.mean() else 'quelques provinces très peu dotées'}."
        )
        if s.std() > 0:
            z = (s - s.mean()) / s.std()
            out_z = z[z.abs() > 1.5]
            if len(out_z):
                pts.append("Territoires atypiques (écart > 1,5 écart-type) : "
                           + " ; ".join(f"{i} ({'moins bien' if v > 0 else 'mieux'} doté que la moyenne)" for i, v in out_z.items()) + ".")
        if pd.notna(reg.get(col_sel, np.nan)):
            worse = s[s > reg[col_sel]]
            share_pop = p.loc[worse.index, POP].sum() / p.loc[s.index, POP].sum() * 100
            pts.append(
                f"{len(worse)} province(s) sur {len(s)} sont moins bien dotées que la région ({fmt(reg[col_sel])}) : "
                f"{names(worse.index) if len(worse) else 'aucune'}, soit **{share_pop:.0f} % de la population** analysée. "
                f"Le plus fort écart à la région est de {((s / reg[col_sel] - 1) * 100).max():+.0f} % ({s.idxmax()})."
            )
        hist = data[(data["niveau"] == "Province") & data["territoire"].isin(sel_prov)].pivot(
            index="reference_year", columns="territoire", values=col_sel)
        cvh = (hist.std(axis=1) / hist.mean(axis=1) * 100)[hist.notna().sum(axis=1) >= 3]
        if len(cvh) >= 2:
            pts.append(
                f"Dans le temps, la dispersion entre provinces passe de {cvh.iloc[0]:.0f} % ({cvh.index[0]}) à "
                f"{cvh.iloc[-1]:.0f} % ({cvh.index[-1]}) : "
                + ("les écarts se réduisent." if cvh.iloc[-1] < cvh.iloc[0] - 1
                   else "les écarts s'accroissent." if cvh.iloc[-1] > cvh.iloc[0] + 1 else "les écarts sont stables.")
            )
        if len(s) >= 4:
            q1, q3 = s.quantile(0.25), s.quantile(0.75)
            pts.append(f"Le quart des provinces les mieux dotées a un ratio ≤ {fmt(q1)} ; le quart le moins bien doté ≥ {fmt(q3)} "
                       f"(écart interquartile : {fmt(q3 - q1)}).")
        analysis(pts)

        st.markdown("**Carte de l'indicateur sélectionné**")
        province_map(s, label(col_sel), scale="RdYlGn_r", size=p[POP], key="map_disparities")

    st.markdown("#### Carte thermique des écarts à la moyenne régionale")
    st.caption("Rouge : offre inférieure à la moyenne régionale (plus d'habitants par unité) · Vert : offre supérieure. "
               "Valeurs en % d'écart.")
    usable = [c for c in RATIO_COLS if c in p.columns and p[c].notna().sum() >= 3 and pd.notna(reg.get(c, np.nan))]
    if usable and len(reg):
        rel = (p[usable].div(reg[usable]) - 1) * 100
        rel.columns = [label(c) for c in usable]
        fig = px.imshow(rel.T, color_continuous_scale="RdYlGn_r", zmin=-100, zmax=100, aspect="auto",
                        text_auto=".0f", labels=dict(color="Écart (%)"))
        fig.update_layout(height=max(500, 26 * len(usable)))
        st.plotly_chart(fig, width="stretch")

        mean_gap = rel.mean(axis=1).sort_values()
        n_worse = (rel > 0).sum(axis=1).sort_values(ascending=False)
        stack_rel = rel.stack()
        spread_ind = (rel.max() - rel.min()).sort_values(ascending=False)
        pts = [
            f"Écart moyen à la région, tous indicateurs confondus : **{mean_gap.index[0]}** est le mieux positionné "
            f"({mean_gap.iloc[0]:+.0f} %) et **{mean_gap.index[-1]}** le moins bien ({mean_gap.iloc[-1]:+.0f} %).",
            f"{n_worse.index[0]} est moins bien doté que la région sur {n_worse.iloc[0]} indicateurs sur {len(usable)} ; "
            f"{n_worse.index[-1]} sur {n_worse.iloc[-1]} seulement.",
            f"{(stack_rel > 0).mean() * 100:.0f} % des cases (province × indicateur) sont moins favorables que la moyenne régionale ; "
            f"l'écart le plus extrême est de {stack_rel.loc[stack_rel.abs().idxmax()]:+.0f} % "
            f"({stack_rel.abs().idxmax()[0]}, {stack_rel.abs().idxmax()[1]}).",
            f"Indicateurs où les provinces divergent le plus : {names(spread_ind.index[:2])} "
            f"(amplitude de {spread_ind.iloc[0]:.0f} et {spread_ind.iloc[1]:.0f} points).",
        ]
        analysis(pts)

    st.markdown("#### Tableau récapitulatif des inégalités pour tous les indicateurs")
    rows = []
    for c in RATIO_COLS:
        v = p[c].dropna()
        if len(v) >= 3:
            rows.append(
                {
                    "Indicateur": label(c),
                    "Nb territoires": len(v),
                    "Min": v.min(),
                    "Max": v.max(),
                    "Ratio max/min": v.max() / v.min(),
                    "Coef. de variation (%)": v.std() / v.mean() * 100,
                }
            )
    if rows:
        ineq = pd.DataFrame(rows).sort_values("Coef. de variation (%)", ascending=False)
        st.dataframe(
            ineq.style.format({"Min": "{:,.0f}", "Max": "{:,.0f}", "Ratio max/min": "{:.1f}", "Coef. de variation (%)": "{:.0f}"})
            .background_gradient(subset=["Coef. de variation (%)"], cmap="Reds"),
            width="stretch",
            hide_index=True,
        )
        top3, bot = ineq.head(3), ineq.tail(2)
        pts = [
            f"Les indicateurs les plus inégalitaires entre provinces sont : "
            + " ; ".join(f"{r['Indicateur']} (CV {r['Coef. de variation (%)']:.0f} %, ×{r['Ratio max/min']:.1f})" for _, r in top3.iterrows()) + ".",
            f"À l'inverse, les plus homogènes : "
            + " ; ".join(f"{r['Indicateur']} (CV {r['Coef. de variation (%)']:.0f} %)" for _, r in bot.iterrows()) + ".",
            f"{(ineq['Ratio max/min'] >= 3).sum()} indicateur(s) sur {len(ineq)} présentent un rapport max/min d'au moins 3, "
            f"et le CV médian est de {ineq['Coef. de variation (%)'].median():.0f} %.",
        ]
        analysis(pts)

with tabs[3]:
    st.markdown("### Accessibilité : milieu rural vs milieu urbain")
    svc_name = st.selectbox("Type de service", list(SERVICES), key="svc")
    key = SERVICES[svc_name]
    c_r = f"{PREFIX}{key} (Rural)"
    c_u = f"{PREFIX}{key} (Urbain)"
    c_t = f"{PREFIX}{key} (Total)"

    sub = p[[c_r, c_u, c_t, POP, POP_R]].copy()
    sub["Taux de ruralité (%)"] = sub[POP_R] / sub[POP] * 100
    sub["Rapport rural / urbain"] = sub[c_r] / sub[c_u]

    plot_df = sub[[c_r, c_u]].rename(columns={c_r: "Rural", c_u: "Urbain"}).reset_index().melt(
        id_vars="territoire", var_name="Milieu", value_name="Habitants par unité"
    ).dropna()
    fig = px.bar(plot_df, x="territoire", y="Habitants par unité", color="Milieu", barmode="group",
                 color_discrete_map={"Rural": "#8c564b", "Urbain": "#1f77b4"})
    fig.update_layout(height=430, xaxis_title=None, legend_title=None)
    st.plotly_chart(fig, width="stretch")

    pts = []
    both = sub[[c_r, c_u]].dropna()
    if len(both):
        rr = both[c_r].mean()
        ru_m = both[c_u].mean()
        pts.append(
            f"Pour {svc_name}, un habitant rural dispose en moyenne d'une unité pour **{fmt(rr)}** habitants contre "
            f"**{fmt(ru_m)}** en milieu urbain : l'offre rurale est **×{rr / ru_m:.1f}** plus diluée."
            if rr >= ru_m else
            f"Pour {svc_name}, le ratio moyen est de {fmt(rr)} hab./unité en rural contre {fmt(ru_m)} en urbain : "
            "le milieu rural est en moyenne mieux pourvu que le milieu urbain."
        )
        worse_r = both[both[c_r] > both[c_u]]
        pts.append(
            f"Le rural est moins bien servi que l'urbain dans **{len(worse_r)} province(s) sur {len(both)}**"
            + (f" ({names(worse_r.index)})." if len(worse_r) else ".")
        )
        gaps = (both[c_r] - both[c_u]).sort_values(ascending=False)
        pts.append(
            f"Plus grand écart absolu rural − urbain : {gaps.index[0]} ({gaps.iloc[0]:+,.0f} hab./unité) ; "
            f"plus faible : {gaps.index[-1]} ({gaps.iloc[-1]:+,.0f})."
            .replace(",", " ")
        )
    analysis(pts)

    a, b = st.columns(2)
    with a:
        st.markdown("**Rapport rural / urbain** (> 1 : le rural est moins bien servi)")
        ru = sub["Rapport rural / urbain"].dropna().sort_values(ascending=False)
        if ru.empty:
            st.info("Données urbaines indisponibles pour cette année.")
        else:
            fig = px.bar(ru.reset_index(), x="territoire", y="Rapport rural / urbain", text="Rapport rural / urbain")
            fig.update_traces(texttemplate="×%{text:.1f}", textposition="outside")
            fig.add_hline(y=1, line_dash="dash", line_color="black")
            fig.update_layout(height=380, xaxis_title=None)
            st.plotly_chart(fig, width="stretch")
            analysis([
                (f"Écart rural/urbain le plus défavorable au rural à **{ru.index[0]}** (×{ru.iloc[0]:.1f}) ; le plus favorable à **{ru.index[-1]}** (×{ru.iloc[-1]:.1f})."
                 if ru.iloc[0] > 1 else
                 f"Le milieu rural est mieux pourvu que l'urbain dans toutes les provinces : rapport de ×{ru.iloc[0]:.1f} à {ru.index[0]} (le moins favorable) "
                 f"à ×{ru.iloc[-1]:.1f} à {ru.index[-1]} (le plus favorable)."),
                f"Rapport médian : ×{ru.median():.1f} ; {(ru > 2).sum()} province(s) dépassent ×2 : "
                f"{names(ru[ru > 2].index) if (ru > 2).any() else 'aucune'}.",
                f"Part de la population rurale dans les provinces où le rapport dépasse 1 : "
                f"{sub.loc[ru[ru > 1].index, POP_R].sum() / sub[POP_R].sum() * 100:.0f} % de la population rurale totale."
                if (ru > 1).any() else None,
            ])
    with b:
        st.markdown("**Ruralité et niveau d'offre**")
        sc = sub.dropna(subset=[c_t, "Taux de ruralité (%)"]).reset_index()
        if len(sc) >= 3:
            fig = px.scatter(sc, x="Taux de ruralité (%)", y=c_t, size=POP, color="territoire",
                             hover_name="territoire", size_max=45)
            fig.update_layout(height=380, showlegend=False, yaxis_title=label(c_t))
            st.plotly_chart(fig, width="stretch")
            r = np.corrcoef(sc["Taux de ruralité (%)"], sc[c_t])[0, 1]
            slope, _ = np.polyfit(sc["Taux de ruralité (%)"], sc[c_t], 1)
            far = sc.loc[(sc[c_t] - sc[c_t].mean()).abs().idxmax()]
            sens = ("positive : plus la province est rurale, moins l'offre est dense" if r > 0
                    else "négative : plus la province est rurale, plus l'offre est dense")
            analysis([
                f"Corrélation de Pearson ruralité / ratio : **r = {r:.2f}** (relation {corr_strength(r)}, {sens}).",
                (f"Pente estimée : {slope:+,.0f} hab./unité pour 1 point de ruralité supplémentaire "
                 f"(soit {slope * 10:+,.0f} pour +10 points).").replace(",", " "),
                f"Province la plus éloignée de la moyenne : {far['territoire']} ({fmt(far[c_t])} hab./unité "
                f"pour {far['Taux de ruralité (%)']:.0f} % de ruralité).",
            ])
        else:
            st.info("Pas assez de données pour le nuage de points.")

    st.markdown("**Cartes : ruralité et écart rural / urbain**")
    m1, m2 = st.columns(2)
    with m1:
        province_map(sub["Taux de ruralité (%)"], "Taux de ruralité (%)", scale="YlOrBr", size=p[POP],
                     decimals=0, key="map_rural_share")
    with m2:
        province_map(sub["Rapport rural / urbain"], f"Rapport rural / urbain ({svc_name})", scale="RdYlGn_r",
                     size=p[POP], decimals=2, key="map_rural_ratio")

    st.markdown("**Population selon le milieu de résidence**")
    pop_df = p[[POP_R, POP_U]].rename(columns={POP_R: "Rurale", POP_U: "Urbaine"}).reset_index().melt(
        id_vars="territoire", var_name="Milieu", value_name="Habitants").dropna()
    fig = px.bar(pop_df, x="territoire", y="Habitants", color="Milieu", barmode="stack",
                 color_discrete_map={"Rurale": "#8c564b", "Urbaine": "#1f77b4"})
    fig.update_layout(height=350, xaxis_title=None, legend_title=None)
    st.plotly_chart(fig, width="stretch")
    rural_share = (p[POP_R] / p[POP] * 100).dropna().sort_values(ascending=False)
    if len(rural_share):
        tot_r = p[POP_R].sum()
        big_r = p[POP_R].sort_values(ascending=False)
        analysis([
            f"La population rurale totale s'élève à **{fmt(tot_r)}** habitants, soit **{tot_r / p[POP].sum() * 100:.0f} %** de la population analysée.",
            f"Les provinces les plus rurales : {rural_share.index[0]} ({rural_share.iloc[0]:.0f} %) et "
            f"{rural_share.index[1]} ({rural_share.iloc[1]:.0f} %) ; la plus urbaine : {rural_share.index[-1]} ({rural_share.iloc[-1]:.0f} %)."
            if len(rural_share) > 1 else None,
            f"{(rural_share > 50).sum()} province(s) comptent une majorité d'habitants ruraux : "
            f"{names(rural_share[rural_share > 50].index) if (rural_share > 50).any() else 'aucune'}.",
            f"En volume, {big_r.index[0]} accueille le plus de ruraux ({fmt(big_r.iloc[0])}, "
            f"{big_r.iloc[0] / tot_r * 100:.0f} % du total rural), ce qui en fait un enjeu majeur pour les soins de proximité.",
        ])

with tabs[4]:
    st.markdown("### Capacité hospitalière et équipements lourds")

    lit_cols = ["Ratio Habitants par lit hospitalier (Public + Privé)", "Ratio Habitants par lit hospitalier (Public)"]
    lit_df = p[lit_cols].rename(columns={lit_cols[0]: "Public + Privé", lit_cols[1]: "Public"}).reset_index().melt(
        id_vars="territoire", var_name="Secteur", value_name="Habitants par lit").dropna()
    st.markdown("**Habitants par lit hospitalier**")
    if lit_df.empty:
        st.info("Données indisponibles.")
    else:
        fig = px.bar(lit_df, x="territoire", y="Habitants par lit", color="Secteur", barmode="group")
        fig.update_layout(height=400, xaxis_title=None, legend_title=None)
        st.plotly_chart(fig, width="stretch")

        tt = p[lit_cols + [POP]].copy()
        tt["Lits (tous secteurs)"] = tt[POP] / tt[lit_cols[0]]
        tt["Lits publics"] = tt[POP] / tt[lit_cols[1]]
        tt["Part du public (%)"] = (tt[lit_cols[0]] / tt[lit_cols[1]] * 100).clip(upper=100)
        tt["Lits pour 1 000 hab."] = 1000 / tt[lit_cols[0]]
        s_l = tt[lit_cols[0]].dropna()
        pts = []
        if len(s_l):
            pts.append(
                f"Capacité estimée : **{fmt(tt['Lits (tous secteurs)'].sum())} lits** (public + privé) pour "
                f"{fmt(tt.loc[s_l.index, POP].sum())} habitants, soit {tt.loc[s_l.index, 'Lits (tous secteurs)'].sum() / tt.loc[s_l.index, POP].sum() * 1000:.2f} lit pour 1 000 hab. "
                f"Meilleure dotation : {s_l.idxmin()} ({tt.loc[s_l.idxmin(), 'Lits pour 1 000 hab.']:.2f} ‰), "
                f"plus faible : {s_l.idxmax()} ({tt.loc[s_l.idxmax(), 'Lits pour 1 000 hab.']:.2f} ‰)."
            )
            if pd.notna(reg.get(lit_cols[0], np.nan)):
                to_reg = ((tt[POP] / reg[lit_cols[0]]) - tt["Lits (tous secteurs)"]).clip(lower=0).dropna()
                if to_reg.sum() > 0:
                    pts.append(
                        f"Pour amener les provinces moins bien dotées au niveau de la moyenne régionale ({fmt(reg[lit_cols[0]])} hab./lit), "
                        f"il faudrait environ **{fmt(to_reg.sum())} lits** de plus, principalement à "
                        f"{to_reg.idxmax()} ({fmt(to_reg.max())})."
                    )
        pub = tt["Part du public (%)"].dropna()
        if len(pub):
            pts.append(
                f"Le secteur public fournit en moyenne **{pub.mean():.0f} %** des lits : de {pub.min():.0f} % ({pub.idxmin()}) "
                f"à {pub.max():.0f} % ({pub.idxmax()}). Là où cette part est faible, l'accès dépend davantage du privé."
            )
        analysis(pts)

        st.markdown("**Carte de la capacité en lits (pour 1 000 habitants)**")
        province_map(tt["Lits pour 1 000 hab."], "Lits pour 1 000 habitants", scale="RdYlGn", size=p[POP],
                     decimals=2, key="map_beds")

    col_a, col_b = st.columns(2)
    with col_a:
        st.markdown("**Scanners (secteur public)**")
        sca = p[["Ratio Habitants par Scanner (Public)", POP]].dropna()
        if sca.empty:
            st.info("Aucune donnée scanner pour les territoires sélectionnés cette année.")
        else:
            sca = sca.assign(**{"Scanners estimés": (sca[POP] / sca["Ratio Habitants par Scanner (Public)"]).round()})
            fig = px.bar(sca.reset_index(), x="territoire", y="Ratio Habitants par Scanner (Public)",
                         hover_data={"Scanners estimés": True})
            fig.update_layout(height=380, xaxis_title=None, yaxis_title="Habitants par scanner")
            st.plotly_chart(fig, width="stretch")
            sr = sca["Ratio Habitants par Scanner (Public)"]
            analysis([
                f"Parc estimé : **{fmt(sca['Scanners estimés'].sum())} scanner(s)** dans les provinces renseignées "
                f"pour {fmt(sca[POP].sum())} habitants ({fmt(sca[POP].sum() / max(sca['Scanners estimés'].sum(), 1))} hab./scanner en moyenne pondérée).",
                f"Écart entre provinces : {fmt(sr.min())} hab./scanner à {sr.idxmin()} contre {fmt(sr.max())} à {sr.idxmax()} (×{sr.max() / sr.min():.1f})."
                if len(sr) > 1 else None,
                f"Provinces au-dessus de la médiane ({fmt(sr.median())}) : {names(sr[sr > sr.median()].index) or 'aucune'}."
                if len(sr) > 2 else None,
            ])
    with col_b:
        st.markdown("**IRM (secteur public) – niveau régional**")
        irm = data[data["niveau"] == "Région"][["reference_year", "Ratio Habitants par IRM (Public)", POP]].dropna()
        if irm.empty:
            st.info("Aucune donnée IRM.")
        else:
            irm = irm.assign(**{"IRM estimées": (irm[POP] / irm["Ratio Habitants par IRM (Public)"]).round()})
            fig = px.bar(irm, x="reference_year", y="Ratio Habitants par IRM (Public)", text="IRM estimées")
            fig.update_traces(texttemplate="%{text:.0f} IRM", textposition="outside")
            fig.update_xaxes(tickvals=irm["reference_year"], title="Année")
            fig.update_layout(height=380, yaxis_title="Habitants par IRM")
            st.plotly_chart(fig, width="stretch")
            irm = irm.sort_values("reference_year")
            first, last = irm.iloc[0], irm.iloc[-1]
            pts = [
                f"Le nombre estimé d'IRM publiques passe de {fmt(first['IRM estimées'])} ({int(first['reference_year'])}) à "
                f"{fmt(last['IRM estimées'])} ({int(last['reference_year'])}).",
                f"Le ratio évolue de {fmt(first['Ratio Habitants par IRM (Public)'])} à {fmt(last['Ratio Habitants par IRM (Public)'])} "
                f"habitants par appareil ({(last['Ratio Habitants par IRM (Public)'] / first['Ratio Habitants par IRM (Public)'] - 1) * 100:+.0f} %) "
                f"alors que la population varie de {(last[POP] / first[POP] - 1) * 100:+.1f} %."
                if len(irm) > 1 else None,
            ]
            analysis(pts)

    dent_cols = ["Ratio Habitants par medecin dentiste (Public + Privé)", "Ratio Habitants par medecin dentiste (Public)"]
    dent = p[dent_cols].rename(
        columns={dent_cols[0]: "Public + Privé", dent_cols[1]: "Public"}
    ).reset_index().melt(id_vars="territoire", var_name="Secteur", value_name="Habitants par dentiste").dropna()
    st.markdown("**Habitants par médecin dentiste**")
    if not dent.empty:
        fig = px.bar(dent, x="territoire", y="Habitants par dentiste", color="Secteur", barmode="group")
        fig.update_layout(height=380, xaxis_title=None, legend_title=None)
        st.plotly_chart(fig, width="stretch")
        dd = p[dent_cols + [POP]].dropna(subset=[dent_cols[0]]).copy()
        dd["Dentistes (tous secteurs)"] = dd[POP] / dd[dent_cols[0]]
        dd["Part du public (%)"] = (dd[dent_cols[0]] / dd[dent_cols[1]] * 100).clip(upper=100)
        sd = dd[dent_cols[0]]
        pts = [
            f"Effectif estimé : **{fmt(dd['Dentistes (tous secteurs)'].sum())} dentistes** (public + privé), soit "
            f"{dd['Dentistes (tous secteurs)'].sum() / dd[POP].sum() * 10_000:.1f} pour 10 000 hab. "
            f"Meilleure couverture : {sd.idxmin()} ({fmt(sd.min())} hab./dentiste) ; plus faible : {sd.idxmax()} ({fmt(sd.max())}), "
            f"soit ×{sd.max() / sd.min():.1f}.",
        ]
        pubd = dd["Part du public (%)"].dropna()
        if len(pubd):
            pts.append(
                f"Le public ne représente en moyenne que **{pubd.mean():.0f} %** des dentistes (de {pubd.min():.0f} % à {pubd.max():.0f} %) : "
                "l'offre dentaire repose très majoritairement sur le privé, ce qui pèse sur l'accessibilité financière."
                if pubd.mean() < 50 else
                f"Le public représente en moyenne {pubd.mean():.0f} % des dentistes (de {pubd.min():.0f} % à {pubd.max():.0f} %)."
            )
        analysis(pts)

with tabs[5]:
    st.markdown("### Indice composite d'accessibilité et priorités territoriales")
    comp_cols = st.multiselect(
        "Indicateurs inclus dans l'indice",
        RATIO_COLS,
        default=[c for c in DEFAULT_COMPOSITE if c in RATIO_COLS],
        format_func=label,
        key="comp_cols",
    )
    if len(comp_cols) < 2:
        st.info("Choisissez au moins deux indicateurs.")
    elif len(p) < 3:
        st.info("Sélectionnez au moins trois provinces pour calculer l'indice.")
    else:
        idx, norm = composite_index(p, comp_cols)
        idx = idx.dropna(subset=["Indice d'accessibilité"]).sort_values("Indice d'accessibilité")
        n = len(idx)
        ranks = idx["Indice d'accessibilité"].rank(method="first")
        idx["Niveau de priorité"] = pd.cut(
            ranks, bins=[0, n / 3, 2 * n / 3, n + 1], labels=["Haute", "Moyenne", "Faible"]
        )
        fig = px.bar(
            idx.reset_index(), x="Indice d'accessibilité", y="territoire", orientation="h",
            color="Niveau de priorité",
            color_discrete_map={"Haute": "#d62728", "Moyenne": "#ff7f0e", "Faible": "#2ca02c"},
            text="Indice d'accessibilité",
        )
        fig.update_traces(texttemplate="%{text:.0f}", textposition="outside")
        fig.update_layout(height=420, yaxis_title=None, xaxis_range=[0, 110])
        st.plotly_chart(fig, width="stretch")
        st.caption(
            "Méthode : pour chaque indicateur, densité (10 000 / ratio) ramenée sur une échelle 0-100 entre la province "
            "la moins bien dotée (0) et la mieux dotée (100) ; l'indice est la moyenne simple des indicateurs "
            "disponibles. Priorité « Haute » = tiers inférieur."
        )

        weakest = norm.idxmin(axis=1)
        strongest = norm.idxmax(axis=1)
        sc_ = idx["Indice d'accessibilité"]
        hi = idx[idx["Niveau de priorité"] == "Haute"].index.tolist()
        zero_cnt = (norm == 0).sum(axis=1)
        pts = [
            f"L'indice va de **{sc_.iloc[0]:.0f}** ({sc_.index[0]}) à **{sc_.iloc[-1]:.0f}** ({sc_.index[-1]}) ; la moyenne est de "
            f"{sc_.mean():.0f} et la médiane de {sc_.median():.0f}, soit un écart de {sc_.iloc[-1] - sc_.iloc[0]:.0f} points entre extrêmes.",
            f"Provinces en priorité haute : **{names(hi)}**. Leur indicateur le plus faible est respectivement : "
            + " ; ".join(f"{t} → {label(weakest[t]).replace('Hab. / ', '')}" for t in hi) + ".",
            f"Le meilleur positionnement ({sc_.index[-1]}) s'appuie surtout sur {label(strongest[sc_.index[-1]]).replace('Hab. / ', '')}.",
        ]
        worst_all = zero_cnt.sort_values(ascending=False)
        if worst_all.iloc[0] > 0:
            pts.append(f"{worst_all.index[0]} est la province la moins bien dotée sur {worst_all.iloc[0]} indicateur(s) sur {len(comp_cols)}.")
        mean_ind = norm.mean().sort_values()
        pts.append(
            f"Indicateur où l'ensemble des provinces est le plus loin du meilleur niveau : {label(mean_ind.index[0]).replace('Hab. / ', '')} "
            f"(score moyen {mean_ind.iloc[0]:.0f}/100)."
        )
        st.markdown("**Carte de l'indice d'accessibilité**")
        province_map(idx["Indice d'accessibilité"], "Indice d'accessibilité (0-100)", scale="RdYlGn",
                     size=p[POP], decimals=0, key="map_index")
        analysis(pts)
        st.dataframe(
            idx.style.format({"Indice d'accessibilité": "{:.1f}"}),
            width="stretch",
        )

        st.markdown("**Profil radar par territoire**")
        default_radar = idx.index[:3].tolist()
        radar_sel = st.multiselect("Territoires à comparer", idx.index.tolist(), default=default_radar, key="radar")
        if radar_sel:
            fig = go.Figure()
            axes = [label(c).replace("Hab. / ", "") for c in comp_cols]
            for t in radar_sel:
                vals = norm.loc[t].fillna(0).tolist()
                fig.add_trace(go.Scatterpolar(r=vals + vals[:1], theta=axes + axes[:1], fill="toself", name=t, opacity=0.55))
            fig.update_layout(polar=dict(radialaxis=dict(range=[0, 100])), height=520)
            st.plotly_chart(fig, width="stretch")

            sel_norm = norm.loc[radar_sel]
            pts = []
            for t in radar_sel:
                row = sel_norm.loc[t].dropna()
                if len(row):
                    pts.append(
                        f"**{t}** : score moyen {row.mean():.0f}/100 ; point fort {label(row.idxmax()).replace('Hab. / ', '')} ({row.max():.0f}), "
                        f"point faible {label(row.idxmin()).replace('Hab. / ', '')} ({row.min():.0f})."
                    )
            if len(radar_sel) >= 2:
                spread = (sel_norm.max() - sel_norm.min()).dropna().sort_values(ascending=False)
                if len(spread):
                    pts.append(
                        f"Entre les territoires comparés, l'écart est maximal sur {label(spread.index[0]).replace('Hab. / ', '')} "
                        f"({spread.iloc[0]:.0f} points) et minimal sur {label(spread.index[-1]).replace('Hab. / ', '')} ({spread.iloc[-1]:.0f} points)."
                    )
            analysis(pts)

with tabs[11]:
    st.markdown("### Données nettoyées")
    view = data.drop(columns=["geographic_level", "area"]).rename(columns={"territoire": "Territoire", "niveau": "Niveau", "reference_year": "Année"})
    first = ["Territoire", "Niveau", "Année"]
    view = view[first + [c for c in view.columns if c not in first]]
    st.dataframe(view, width="stretch", hide_index=True)
    st.download_button(
        "⬇️ Télécharger les données nettoyées (CSV)",
        view.to_csv(index=False, sep=";").encode("utf-8-sig"),
        file_name="donnees_sante_nettoyees.csv",
        mime="text/csv",
    )

    if len(proj):
        st.markdown("### Projection démographique")
        st.dataframe(proj.style.format("{:,.0f}"), width="stretch")
        st.download_button(
            "⬇️ Télécharger la projection (CSV)",
            proj.reset_index().to_csv(index=False, sep=";").encode("utf-8-sig"),
            file_name="projection_demographique.csv",
            mime="text/csv",
        )

with tab_accessibility:

    st.subheader("Analyse de l’accessibilité territoriale")

    st.markdown(
        """
        Compare les distances calculées sur le réseau routier entre les communes
        et différentes catégories de structures de santé.

        Il s’agit de distances sur le réseau routier, et non de temps de trajet estimés.
        """
    )

    available_groups = [
        group for group, columns in DISTANCE_COLUMNS.items()
        if columns["average"] in integrated.columns
    ]

    if available_groups:

        group_choice = st.selectbox(
            "Type de structure de santé",
            available_groups,
            format_func=lambda x: DESTINATION_LABELS.get(x, x),
            key="access_group",
        )

        average_col = DISTANCE_COLUMNS[group_choice]["average"]
        p90_col = DISTANCE_COLUMNS[group_choice]["p90"]

        display_cols = [
            col for col in [
                "province",
                "commune",
                average_col,
                p90_col,
            ]
            if col in integrated.columns
        ]

        access_table = integrated.copy()

        if selected_provinces:
            access_table = access_table[
                access_table["_province_key"].isin(selected_provinces)
            ]

        for col in [average_col, p90_col]:

            if col in access_table.columns:
                access_table[col] = pd.to_numeric(
                    access_table[col],
                    errors="coerce",
                )

        st.markdown("### Résultats à l’échelle communale")

        access_display = access_table[display_cols].sort_values(
            average_col,
            ascending=False,
        ).rename(columns={
            "province": "Province",
            "commune": "Commune",
            average_col: "Distance moyenne pondérée par la population (km)",
            p90_col: "90e percentile de distance (km)",
        })
        st.dataframe(
            access_display,
            use_container_width=True,
            hide_index=True,
        )

        if average_col in access_table.columns:

            chart_data = (
                access_table
                .dropna(subset=[average_col])
                .sort_values(average_col, ascending=False)
                .head(20)
                .set_index("commune")
            )
            chart_data.index.name = "Commune"

            st.markdown(
                "### Communes présentant les distances pondérées par la population les plus élevées"
            )

            st.bar_chart(
                chart_data[[average_col]].rename(columns={
                    average_col: "Distance moyenne pondérée par la population (km)"
                }),
                horizontal=True,
            )

    else:

        st.warning(
            "Aucune colonne de distance d’accessibilité à l’échelle communale n’a été trouvée."
        )

    st.divider()

    st.markdown("### Accessibilité par réseau routier à l’échelle des douars")

    if not accessibility.empty:

        group_col = find_column(
            accessibility,
            ["destination_group"],
        )

        distance_col = find_column(
            accessibility,
            [
                "estimated_access_distance_m",
                "network_distance_m",
            ],
        )

        if group_col and distance_col:

            route_data = accessibility.copy()

            route_data["_distance_km"] = (
                pd.to_numeric(
                    route_data[distance_col],
                    errors="coerce",
                ) / 1000
            )

            route_data = route_data.dropna(
                subset=["_distance_km"]
            )

            route_summary = (
                route_data.groupby(group_col)["_distance_km"]
                .agg(
                    douar_records="count",
                    mean_distance_km="mean",
                    median_distance_km="median",
                    p90_distance_km=lambda x: x.quantile(0.90),
                )
                .reset_index()
            )

            route_summary = route_summary.rename(columns={
                group_col: "Type de destination",
                "douar_records": "Nombre de douars",
                "mean_distance_km": "Distance moyenne (km)",
                "median_distance_km": "Distance médiane (km)",
                "p90_distance_km": "90e percentile de distance (km)",
            })
            st.dataframe(
                route_summary,
                use_container_width=True,
                hide_index=True,
            )

        else:

            st.info(
                "Les champs attendus relatifs au type de destination ou à la distance sont introuvables."
            )

    else:

        st.warning(
            "Le jeu de données sur l’accessibilité des douars est indisponible."
        )


with tab_resources:

    st.subheader("Répartition des ressources sanitaires")

    st.markdown(
        """
        Cette section distingue les établissements de santé cartographiés dans OpenStreetMap
        des indicateurs issus de la Carte sanitaire officielle.
        """
    )

    st.markdown("### Établissements de santé cartographiés")

    if not healthcare.empty:

        category_summary = (
            healthcare["facility_category"]
            .value_counts()
            .rename_axis("Catégorie d’établissement")
            .reset_index(name="Nombre d’établissements cartographiés")
        )

        st.dataframe(
            category_summary,
            use_container_width=True,
            hide_index=True,
        )

        st.bar_chart(
            category_summary.set_index(
                "Catégorie d’établissement"
            ),
            horizontal=True,
        )

    st.divider()

    st.markdown("### Indicateurs officiels de la Carte sanitaire")

    resource_columns = [
        col for col in integrated.columns
        if (
            str(col).lower().startswith("cs_")
            or str(col).lower().startswith("indicator_")
        )
    ]

    keywords = [
        "doctor",
        "physician",
        "personnel",
        "staff",
        "essp",
        "bed",
        "hospital",
        "health",
        "equipment",
        "medical",
    ]

    resource_columns = [
        col for col in resource_columns
        if any(
            word in str(col).lower()
            for word in keywords
        )
    ]

    if resource_columns and "province" in integrated.columns:

        # Provincial values may be repeated across commune rows.
        # Keep one record per province instead of summing them.

        province_resources = (
            integrated
            .groupby("province", as_index=False)[resource_columns]
            .first()
        )

        resource_display = province_resources.rename(columns={
            "province": "Province",
        })
        st.dataframe(
            resource_display,
            use_container_width=True,
            hide_index=True,
        )

        numeric_resources = [
            col for col in resource_columns
            if pd.to_numeric(
                integrated[col],
                errors="coerce",
            ).notna().any()
        ]

        if numeric_resources:

            selected_resource = st.selectbox(
                "Explorer un indicateur de ressource",
                numeric_resources,
            )

            chart_data = province_resources[
                ["province", selected_resource]
            ].copy()

            chart_data[selected_resource] = pd.to_numeric(
                chart_data[selected_resource],
                errors="coerce",
            )

            chart_data = chart_data.rename(columns={
                "province": "Province",
            })
            st.bar_chart(
                chart_data.set_index("Province"),
                horizontal=True,
            )

    else:

        st.warning(
            "Aucun indicateur officiel de ressources sanitaires identifiable n’a été trouvé."
        )


with tab_optimization:

    st.subheader("Optimisation hypothétique des sites par province")

    st.markdown(
        """
        L’optimisation identifie un douar candidat par province et par scénario de rayon,
        sous réserve des contraintes définies dans `radius_optimal.py`.
        """
    )

    if not optimal_sites.empty:

        sites_table = optimal_sites.drop(
            columns="geometry",
            errors="ignore",
        ).copy()

        if selected_provinces:
            sites_table = sites_table[
                sites_table["_province_key"].isin(selected_provinces)
            ]

        if selected_radius is not None:
            sites_table = sites_table[
                sites_table["radius_km"] == selected_radius
            ]

        if "radius_km" in sites_table.columns:

            summary = (
                sites_table.groupby("radius_km")
                .agg(
                    provinces_with_selected_site=("province", "nunique"),
                    total_additional_population=(
                        "additional_population_covered",
                        "sum",
                    ),
                )
                .reset_index()
            )

            st.markdown("### Synthèse des scénarios")

            summary = summary.rename(columns={
                "radius_km": "Rayon (km)",
                "provinces_with_selected_site": "Provinces avec un site retenu",
                "total_additional_population": "Population supplémentaire couverte",
            })
            st.dataframe(
                summary,
                use_container_width=True,
                hide_index=True,
            )

            if not summary.empty:

                st.bar_chart(
                    summary.set_index("Rayon (km)")[
                        ["Population supplémentaire couverte"]
                    ],
                )

        st.divider()

        st.markdown("### Emplacements hypothétiques retenus")

        preferred_columns = [
            "province",
            "radius_km",
            "douar_name",
            "commune",
            "douar_type",
            "candidate_douar_population",
            "additional_population_covered",
            "population_reached_from_candidate_within_radius",
            "distance_to_existing_hospital_m",
        ]

        visible_columns = [
            col for col in preferred_columns
            if col in sites_table.columns
        ]

        if visible_columns:
            sites_display = sites_table[visible_columns].sort_values(
                ["radius_km", "province"]
            ).rename(columns={
                "province": "Province",
                "radius_km": "Rayon (km)",
                "douar_name": "Douar candidat",
                "commune": "Commune",
                "douar_type": "Type de douar",
                "candidate_douar_population": "Population du douar candidat",
                "additional_population_covered": "Population supplémentaire couverte",
                "population_reached_from_candidate_within_radius": "Population atteinte dans le rayon",
                "distance_to_existing_hospital_m": "Distance à l’hôpital existant (m)",
            })
            st.dataframe(
                sites_display,
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info(
                "Aucun attribut d’optimisation à afficher n’a été trouvé."
            )

    else:

        st.warning(
            "Le fichier GeoPackage des sites optimaux n’a pas pu être chargé. "
            "Vérifiez le dossier ProvinceOptimalSites."
        )

    st.divider()

    st.markdown("### Vérification des résultats d’optimisation par province")

    gains = safe_read_csv(OPTIMAL_GAINS_CSV)

    if not gains.empty:

        if selected_provinces and "province" in gains.columns:

            gains["_province_key"] = (
                gains["province"].apply(canonical_province)
            )

            gains = gains[
                gains["_province_key"].isin(selected_provinces)
            ]

        gains_display = gains.drop(
            columns="_province_key",
            errors="ignore",
        ).rename(columns={
            "province": "Province",
            "radius_km": "Rayon (km)",
            "candidate_count": "Nombre de douars candidats",
            "selected_site": "Site retenu",
            "additional_population_covered": "Population supplémentaire couverte",
            "population_reached_from_candidate_within_radius": "Population atteinte dans le rayon",
        })
        st.dataframe(
            gains_display,
            use_container_width=True,
            hide_index=True,
        )

with tab_map:

    st.subheader("Carte intégrée des ressources sanitaires et des sites optimaux")

    st.caption(""
    )

    valid_geometries = map_communes_f[
        valid_geometry(map_communes_f)
    ].copy()

    if not valid_geometries.empty:

        minx, miny, maxx, maxy = (
            valid_geometries.total_bounds
        )

        centre = [
            (miny + maxy) / 2,
            (minx + maxx) / 2,
        ]

    else:
        centre = [35.0, -5.5]

    atrium_map = folium.Map(
        location=centre,
        zoom_start=8,
        tiles="OpenStreetMap",
        control_scale=True,
    )


    if show_boundaries and not valid_geometries.empty:

        valid_geometries["_tooltip_commune"] = (
            valid_geometries["map_commune_name"]
            .fillna("Non renseigné")
            .astype(str)
        )

        valid_geometries["_tooltip_population"] = (
            valid_geometries["map_population"]
            .apply(lambda x: fmt_spatial(x, 0))
        )

        valid_geometries["_tooltip_douars"] = (
            valid_geometries["map_douars"]
            .apply(lambda x: fmt_spatial(x, 0))
        )

        folium.GeoJson(
            valid_geometries,
            name="Limites des communes",
            style_function=lambda feature: {
                "fillColor": "#8FA9BF",
                "color": "#40566B",
                "weight": 0.8,
                "fillOpacity": 0.12,
            },
            tooltip=folium.GeoJsonTooltip(
                fields=[
                    "_tooltip_commune",
                    "_tooltip_population",
                    "_tooltip_douars",
                ],
                aliases=[
                    "Commune :",
                    "Population :",
                    "Nombre de douars :",
                ],
                localize=True,
            ),
        ).add_to(atrium_map)


    if show_douars:

        douar_layer = MarkerCluster(
            name="Douars ruraux",
            show=True,
        )

        name_col = find_column(
            origins_f,
            ["douar_name", "name", "nom_douar"],
        )

        for _, row in origins_f.iterrows():

            if row.geometry is None or row.geometry.is_empty:
                continue

            if row.geometry.geom_type != "Point":
                continue

            point = row.geometry

            name = (
                row.get(name_col, "Non renseigné")
                if name_col
                else "Non renseigné"
            )

            population = row.get(
                "_population",
                np.nan,
            )

            popup = (
                f"<b>Douar :</b> {safe_html(name)}<br>"
                f"<b>Population :</b> {fmt_spatial(population, 0)}"
            )

            folium.CircleMarker(
                location=[point.y, point.x],
                radius=3,
                color="#2878B5",
                fill=True,
                fill_color="#2878B5",
                fill_opacity=0.7,
                weight=1,
                tooltip=str(name),
                popup=folium.Popup(
                    popup,
                    max_width=280,
                ),
            ).add_to(douar_layer)

        douar_layer.add_to(atrium_map)


    if show_facilities:

        facility_layer = MarkerCluster(
            name="Établissements de santé existants",
            show=True,
        )

        facility_name_col = find_column(
            healthcare_f,
            ["name", "facility_name"],
        )

        category_colors = {
            "hospital": "#C0392B",
            "clinic": "#2878B5",
            "doctor": "#7D3C98",
            "pharmacy": "#229954",
            "dentist": "#8E44AD",
            "laboratory": "#117864",
        }

        for _, row in healthcare_f.iterrows():

            if row.geometry is None or row.geometry.is_empty:
                continue

            if row.geometry.geom_type != "Point":
                continue

            point = row.geometry

            category = str(
                row.get("facility_category", "Autre")
            )
            category_labels = {
                "hospital": "Hôpital",
                "clinic": "Clinique",
                "health_post": "Dispensaire",
                "doctors": "Médecins",
                "doctor": "Médecin",
                "pharmacy": "Pharmacie",
                "dentist": "Dentiste",
                "laboratory": "Laboratoire",
                "other": "Autre",
            }
            category = category_labels.get(category.lower(), category)

            name = (
                row.get(facility_name_col, "Établissement sans nom")
                if facility_name_col
                else "Établissement sans nom"
            )

            color = "#777777"

            for key, candidate_color in category_colors.items():

                if key in category.lower():
                    color = candidate_color
                    break

            popup = (
                f"<b>{safe_html(name)}</b><br>"
                f"<b>Catégorie :</b> {safe_html(category)}"
            )

            folium.CircleMarker(
                location=[point.y, point.x],
                radius=6,
                color=color,
                fill=True,
                fill_color=color,
                fill_opacity=0.9,
                popup=folium.Popup(
                    popup,
                    max_width=300,
                ),
                tooltip=str(name),
            ).add_to(facility_layer)

        facility_layer.add_to(atrium_map)


    if show_optimal_sites and not optimal_sites.empty:

        sites = optimal_sites.copy()

        if selected_provinces:
            sites = sites[
                sites["_province_key"].isin(selected_provinces)
            ]

        if selected_radius is not None and "radius_km" in sites.columns:
            sites = sites[
                sites["radius_km"] == selected_radius
            ]

        site_layer = folium.FeatureGroup(
            name="Sites hypothétiques optimaux",
            show=True,
        )

        for _, row in sites.iterrows():

            if row.geometry is None or row.geometry.is_empty:
                continue

            if row.geometry.geom_type != "Point":
                continue

            point = row.geometry

            name = row.get("douar_name", "Non renseigné")
            province = row.get("province", "Non renseigné")
            commune = row.get("commune", "Non renseigné")
            radius = row.get("radius_km", "N/A")

            gain = row.get(
                "additional_population_covered",
                np.nan,
            )

            popup = (
                "<b>Site hypothétique optimal</b><br>"
                f"<b>Douar :</b> {safe_html(name)}<br>"
                f"<b>Province :</b> {safe_html(province)}<br>"
                f"<b>Commune :</b> {safe_html(commune)}<br>"
                f"<b>Scénario :</b> {radius} km<br>"
                f"<b>Population supplémentaire couverte :</b> {fmt_spatial(gain, 0)}"
            )

            folium.Marker(
                location=[point.y, point.x],
                tooltip="Site hypothétique optimal",
                popup=folium.Popup(
                    popup,
                    max_width=330,
                ),
                icon=folium.Icon(
                    color="purple",
                    icon="plus",
                    prefix="fa",
                ),
            ).add_to(site_layer)

        site_layer.add_to(atrium_map)


    if show_legacy_sites and not legacy_sites.empty:

        legacy = legacy_sites.copy()

        if selected_provinces:
            legacy = legacy[
                legacy["_province_key"].isin(selected_provinces)
            ]

        legacy_layer = folium.FeatureGroup(
            name="Sites hypothétiques à l’échelle régionale",
            show=True,
        )

        for _, row in legacy.iterrows():

            if row.geometry is None or row.geometry.is_empty:
                continue

            if row.geometry.geom_type != "Point":
                continue

            point = row.geometry

            folium.CircleMarker(
                location=[point.y, point.x],
                radius=7,
                color="#E67E22",
                fill=True,
                fill_color="#E67E22",
                fill_opacity=0.9,
                tooltip="Site hypothétique à l’échelle régionale",
            ).add_to(legacy_layer)

        legacy_layer.add_to(atrium_map)


    folium.LayerControl(
        collapsed=False,
    ).add_to(atrium_map)

    st_folium(
        atrium_map,
        use_container_width=True,
        height=750,
    )


st.divider()

st.caption(
    "Clarion | Datathon 2026 | Tanger-Tétouan-Al Hoceima, Maroc"
)
