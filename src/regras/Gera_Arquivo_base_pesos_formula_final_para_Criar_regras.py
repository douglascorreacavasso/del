import os
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import PatternFill
import datetime as _dt

# ----- CONFIGURAÇÃO -----
pasta_dados = 'Dados_mega_formulas'
arquivo_entrada = 'mega_historico_completo.xlsx'
arquivo_saida = 'TESTES_AGRUPAMENTO.xlsx'

colunas_rh = ['A1_RH0', 'A1_RH1', 'A1_RH2', 'A1_RH3', 'A1_RH4', 'A1_RH5']
valores_2927 = [-5.5, -12.5, -10.0, -11.0, -6.5, -5.5]

fill_verde_limao = PatternFill(start_color="C7EA46", end_color="C7EA46", fill_type="solid")
fill_amarelo = PatternFill(start_color="FFFF00", end_color="FFFF00", fill_type="solid")

caminho_entrada = os.path.join(pasta_dados, arquivo_entrada)
caminho_saida = os.path.join(pasta_dados, arquivo_saida)

if not os.path.isdir(pasta_dados):
    raise FileNotFoundError(f"Pasta não encontrada: {pasta_dados}")
if not os.path.exists(caminho_entrada):
    raise FileNotFoundError(f"Arquivo de entrada não encontrado: {caminho_entrada}")

# ----- LEITURA DO ARQUIVO (primeira aba) -----
# Lê com pandas; se as colunas já são numéricas, pandas mantém corretamente.
df = pd.read_excel(caminho_entrada, sheet_name=0, dtype=object)

# ----- TRATAMENTO SE ALGUM VALOR VIER COMO STRING COM VÍRGULA -----
# Converte apenas as colunas RH: se valor for texto e contiver vírgula, troca por ponto; então to_numeric.
for c in colunas_rh:
    if c not in df.columns:
        raise KeyError(f"Coluna esperada não encontrada: {c}")
    def to_num_safe(x):
        if pd.isna(x):
            return pd.NA
        if isinstance(x, str):
            xs = x.strip()
            # se tem vírgula e não tem ponto decimal, troca vírgula por ponto
            if ',' in xs and '.' not in xs:
                xs = xs.replace(',', '.')
            # tenta converter
            try:
                return float(xs)
            except Exception:
                return pd.NA
        # se já é numérico
        try:
            return float(x)
        except Exception:
            return pd.NA
    df[c] = df[c].apply(to_num_safe)

# ----- ENCONTRAR LINHAS COM PELO MENOS 1 CORRESPONDÊNCIA -----
valores_set = set(valores_2927)
mask_corresp = df[colunas_rh].apply(lambda row: any((pd.notna(v) and float(v) in valores_set) for v in row.values), axis=1)
indices_corresp = df.index[mask_corresp].tolist()

# ----- MONTAR NOVO ARQUIVO E PREENCHER -----
wb = Workbook()
ws = wb.active
ws.title = "Dados_Completos"

# Escrever cabeçalho
for j, col in enumerate(df.columns, start=1):
    ws.cell(row=1, column=j, value=col)

# Escrever todas as linhas originais (preservando valores)
for i, row_idx in enumerate(df.index, start=2):
    row = df.loc[row_idx]
    for j, col in enumerate(df.columns, start=1):
        val = row[col]
        # escreve número com formato float quando numérico, senão escreve tal qual
        ws.cell(row=i, column=j, value=(None if pd.isna(val) else (float(val) if isinstance(val, (int, float)) else val)))

# Aba de análise
ws2 = wb.create_sheet(title="Analise_Agrupamento")
for j, col in enumerate(df.columns, start=1):
    ws2.cell(row=1, column=j, value=col)

linha_saida = 2
copiados = set()

for idx in indices_corresp:
    idx_anterior = idx - 1
    # copia a linha anterior (amarelo nas colunas RH)
    if idx_anterior in df.index and idx_anterior not in copiados:
        linha = df.loc[idx_anterior]
        for j, col in enumerate(df.columns, start=1):
            val = linha[col]
            cell = ws2.cell(row=linha_saida, column=j, value=(None if pd.isna(val) else (float(val) if isinstance(val, (int, float)) else val)))
            if col in colunas_rh:
                cell.fill = fill_amarelo
        copiados.add(idx_anterior)
        linha_saida += 1

    # copia a linha correspondente (verde-limão nas células RH que coincidem)
    if idx not in copiados:
        linha = df.loc[idx]
        for j, col in enumerate(df.columns, start=1):
            val = linha[col]
            cell = ws2.cell(row=linha_saida, column=j, value=(None if pd.isna(val) else (float(val) if isinstance(val, (int, float)) else val)))
            if col in colunas_rh:
                try:
                    vnum = float(val) if pd.notna(val) else None
                except Exception:
                    vnum = None
                if vnum in valores_set:
                    cell.fill = fill_verde_limao
        copiados.add(idx)
        linha_saida += 1

# ----- SALVAR -----
wb.save(caminho_saida)
print(f"Arquivo salvo em: {caminho_saida}")








# =====================================================================
# BARRA ÚNICA — PADRÃO A
# PROCESSAMENTO ASTROLÓGICO + NUMEROLOGIA + ASPECTOS + CASAS +
# DIGNIDADES + PARTES ÁRABES + PROGRESSÕES + CICLOS + ESTADO DO DIA
# =====================================================================

import os
import math
import numpy as np
# from datetime import datetime as _dt
import datetime as _dt
from math import floor
from skyfield.api import load, Topos
from openpyxl import load_workbook

print("\n🌌 Iniciando BLOCO ÚNICO PADRÃO A...")

# -----------------------------------------------
# 0) CONFIGURAÇÕES GERAIS
# -----------------------------------------------
LAT_PADRAO = -23.5505
LON_PADRAO = -46.6333
HORA_PADRAO = 20
MINUTO_PADRAO = 0

PLANETAS = ["Lua","Mercurio","Venus","Marte","Jupiter","Saturno","Urano","Netuno"]

PLANET_MAP = {
    "Lua": "moon",
    "Mercurio": "mercury",
    "Venus": "venus",
    "Marte": "mars",
    "Jupiter": "jupiter barycenter",
    "Saturno": "saturn barycenter",
    "Urano": "uranus barycenter",
    "Netuno": "neptune barycenter"
}

ASPECTS = {
    "Conj": 0,
    "Opos": 180,
    "Quad": 90,
    "Tri": 120,
    "Sex": 60
}
orb_default = {"Conj":6,"Opos":6,"Quad":6,"Tri":6,"Sex":4}


ZODMAP = {
    'Aries': (1,1,1),
    'Touro': (2,2,2),
    'Gemeos': (3,3,3),
    'Cancer': (4,4,1),
    'Leao': (5,1,2),
    'Virgem': (6,2,3),
    'Libra': (7,3,1),
    'Escorpiao': (8,4,2),
    'Sagitario': (9,1,3),
    'Capricornio': (10,2,1),
    'Aquario': (11,3,2),
    'Peixes': (12,4,3),
}

# -----------------------------------------------
# 1) GARANTIR KERNEL DE EFEMÉRIDES
# -----------------------------------------------
def garantir_kernel():
    for k in ["de430.bsp", "de421.bsp"]:
        try:
            load(k)
            return k
        except:
            pass
    raise RuntimeError("❌ Nenhum kernel JPL pôde ser carregado!")

KERNEL = garantir_kernel()
ts = load.timescale()
eph = load(KERNEL)
earth = eph["earth"]
sun = eph["sun"]

# -----------------------------------------------
# 2) ABRIR PLANILHA E PREPARAR HEADERS
# -----------------------------------------------
if "Dados_Completos" not in wb.sheetnames:
    raise KeyError("Aba Dados_Completos não existe!")

ws = wb["Dados_Completos"]
headers = [str(c.value) if c.value else "" for c in ws[1]]

if "Data" not in headers:
    raise KeyError("A coluna 'Data' é obrigatória.")

idx_data = headers.index("Data") + 1
idx_lat = headers.index("Latitude")+1 if "Latitude" in headers else None
idx_lon = headers.index("Longitude")+1 if "Longitude" in headers else None

# -----------------------------------------------
# 3) FUNÇÕES AUXILIARES GLOBAIS
# -----------------------------------------------
def safe_float(v, default=None):
    try:
        if v is None or v == "":
            return default
        return float(v)
    except:
        return default

def angulo_reduzido(a, b):
    return abs(((a - b + 180) % 360) - 180)

def zodiac_name(lon):
    z = [
        ('Aries',0),('Touro',30),('Gemeos',60),('Cancer',90),
        ('Leao',120),('Virgem',150),('Libra',180),('Escorpiao',210),
        ('Sagitario',240),('Capricornio',270),('Aquario',300),('Peixes',330)
    ]
    lon = lon % 360
    for s, start in z:
        if start <= lon < start + 30:
            return s
    return "Peixes"

def reduce9(n):
    while n > 9:
        n = sum(int(d) for d in str(n))
    return n

def opposite_sign(sign):
    seq = ['Aries','Touro','Gemeos','Cancer','Leao','Virgem',
           'Libra','Escorpiao','Sagitario','Capricornio','Aquario','Peixes']
    try:
        i = seq.index(sign)
        return seq[(i+6)%12]
    except:
        return None

# -----------------------------------------------
# 4) PREPARAÇÃO DA ESTRUTURA DE COLUNAS (SEM DUPLICAR)
# -----------------------------------------------
def ensure_col(name):
    if name not in headers:
        headers.append(name)
        ws.cell(1, ws.max_column+1, name)

# --- Campos planetários base (por planeta, replicando LUA) ---
PLANET_BASE_FIELDS = [
    'FaseDaLua','PercentualIluminado','DistanciaKm','LongEcl','LatEcl',
    'LongGeo','LatGeo','AscensaoReta','Declinacao','Alt','Az','Paralaxe',
    'VelocidadeAngular','Signo','ElementoZodiacal','Quadrante','ΔDias',
    'SeparacaoSol_Sun','Retrogrado'
]

for P in PLANETAS:
    for camp in PLANET_BASE_FIELDS:
        ensure_col(f"{P}_{camp}")

# --- Pré-processamento astrológico ---
for P in PLANETAS:
    ensure_col(f"PROC_{P}_SignoNum")
    ensure_col(f"PROC_{P}_ElementoNum")
    ensure_col(f"PROC_{P}_QualidadeNum")
    ensure_col(f"PROC_{P}_GrauNoSigno")
    ensure_col(f"PROC_{P}_RetrogradoNum")
    ensure_col(f"PROC_{P}_AcimaHorizonte")
    ensure_col(f"PROC_{P}_IluminacaoBin")

# --- Numerologia ---
ensure_col("PROC_Num_CaminhoVida")
ensure_col("PROC_Num_AnoPessoal")
ensure_col("PROC_Num_MesPessoal")
ensure_col("PROC_Num_DiaPessoal")
ensure_col("PROC_Num_UniversalDia")

# --- Aspectos + Casas ---
for i in range(len(PLANETAS)):
    for j in range(i+1, len(PLANETAS)):
        A = PLANETAS[i]; B = PLANETAS[j]
        ensure_col(f"ASP_{A}_{B}_Angulo")
        for asp in ASPECTS:
            ensure_col(f"ASP_{A}_{B}_{asp}")

for c in ["ASC","MC","DSC","IC"]:
    ensure_col(f"CASA_{c}_Grau")
    ensure_col(f"CASA_{c}_Signo")

for P in PLANETAS:
    ensure_col(f"{P}_CasaNum")

# --- Avançado: dignidades ---
for P in PLANETAS:
    ensure_col(f"ADV_{P}_DignityScore")
    ensure_col(f"ADV_{P}_DignityClass")

# --- Partes árabes ---
for part in ["PartFortuna","PartSol","PartLua"]:
    ensure_col(f"ADV_{part}_Grau")
    ensure_col(f"ADV_{part}_Signo")

# --- Progressões ---
for P in PLANETAS:
    for y in [1,5,10]:
        ensure_col(f"ADV_{P}_Prog_Y{y}_LongEcl")

# --- Ciclos sinódicos ---
pairs = []
for i in range(len(PLANETAS)):
    for j in range(i+1, len(PLANETAS)):
        A=PLANETAS[i]; B=PLANETAS[j]
        pairs.append((A,B))
        ensure_col(f"ADV_{A}_{B}_SynodicPeriod_days")
        ensure_col(f"ADV_{A}_{B}_SynodicPhase_frac")
        ensure_col(f"ADV_{A}_{B}_Angle")

# --- Estado do dia ---
ensure_col("ADV_AspectsCount")
ensure_col("ADV_DignitySum")
ensure_col("ADV_RetrogradeCount")
ensure_col("ADV_NumerologyScore")
ensure_col("ADV_EstadoDia_Score")

print("🧱 Estrutura de colunas preparada (sem duplicações).")


# =====================================================================
# PARTE 2 — PROCESSAMENTO REAL (linha a linha)
# =====================================================================

print("\n🚀 Iniciando processamento completo por linha...")

for r in range(2, ws.max_row + 1):

    # ---------------------------------------------------------------
    # 1) NORMALIZAÇÃO DA DATA — 100% FUNCIONAL (modelo B final)
    # ---------------------------------------------------------------

    raw = ws.cell(r, idx_data).value

    #print(f"DEBUG {r}: repr={repr(raw)} | type={type(raw)}")

    if not raw:
        print(f"⚠️ Linha {r}: Data vazia. Pulando.")
        continue

    # ---- CASO 1: datetime já correto ----
    if isinstance(raw, _dt.datetime):
        dt = raw

    # ---- CASO 2: objeto date ----
    elif isinstance(raw, _dt.date):
        dt = _dt.datetime(raw.year, raw.month, raw.day)

    # ---- CASO 3: string ----
    elif isinstance(raw, str):
        raw_s = raw.strip()

        # tentar formato YYYY-MM-DD
        try:
            dt = _dt.datetime.strptime(raw_s, "%Y-%m-%d")
        except:
            # tentar formato DD/MM/YYYY
            try:
                dt = _dt.datetime.strptime(raw_s, "%d/%m/%Y")
            except:
                print(f"⚠️ Linha {r}: Data inválida '{raw}'. Pulando.")
                continue

    else:
        print(f"⚠️ Linha {r}: Tipo de dado inválido '{raw}'. Pulando.")
        continue
        
    # OBJETO SKYFIELD — FINAL
    t = ts.utc(dt.year, dt.month, dt.day, HORA_PADRAO, MINUTO_PADRAO)

    # ---------------------------------------------------------------
    # 2) LOCALIZAÇÃO (latitude / longitude)
    # ---------------------------------------------------------------
    try:
        lat = safe_float(ws.cell(r, idx_lat).value, LAT_PADRAO) if idx_lat else LAT_PADRAO
    except:
        lat = LAT_PADRAO

    try:
        lon = safe_float(ws.cell(r, idx_lon).value, LON_PADRAO) if idx_lon else LON_PADRAO
    except:
        lon = LON_PADRAO

    loc = earth + Topos(latitude_degrees=lat, longitude_degrees=lon)
    obs = loc.at(t)

    # ---------------------------------------------------------------
    # 3) DADOS PLANETÁRIOS COMPLETOS
    # ---------------------------------------------------------------
    sun_ast = obs.observe(sun).apparent()
    planet_lon = {}   # usado em aspectos, casas, dignidades, progressões

    for P in PLANETAS:
        body = eph[PLANET_MAP[P]]

        ast = obs.observe(body).apparent()
        alt, az, dist = ast.altaz()
        ra, dec, _ = ast.radec()
        lon_ecl, lat_ecl, _ = ast.ecliptic_latlon()

        planet_lon[P] = lon_ecl.degrees

        # iluminação aproximada
        try:
            vb = body.at(t).position.km
            vs = sun.at(t).position.km
            ve = earth.at(t).position.km
            fase = angulo_reduzido(
                math.degrees(math.acos(
                    np.dot(vs-vb, ve-vb) /
                    (np.linalg.norm(vs-vb)*np.linalg.norm(ve-vb))
                )),
                0
            )
            ilum = (1 + math.cos(math.radians(fase))) / 2
        except:
            ilum = None

        # separação solar
        try:
            sep = ast.separation_from(sun_ast).degrees
        except:
            sep = None

        # velocidade angular (1h depois)
        try:
            t2 = ts.utc(dt.year, dt.month, dt.day, HORA_PADRAO + 1)
            lon2 = body.at(t2).ecliptic_latlon()[1].degrees
            vel = ((lon2 - lon_ecl.degrees + 180) % 360) - 180
        except:
            vel = None

        # retrogradação (avalia mudança de longitude)
        try:
            L_prev = body.at(t - 1).ecliptic_latlon()[1].degrees
            L_next = body.at(t + 1).ecliptic_latlon()[1].degrees
            retr = (L_prev < lon_ecl.degrees > L_next) or (L_prev > lon_ecl.degrees < L_next)
        except:
            retr = False

        # salvar
        colmap = {
            "FaseDaLua": None,
            "PercentualIluminado": round(ilum*100,3) if ilum is not None else None,
            "DistanciaKm": round(dist.km,3),
            "LongEcl": round(lon_ecl.degrees,4),
            "LatEcl": round(lat_ecl.degrees,4),
            "LongGeo": None,
            "LatGeo": None,
            "AscensaoReta": round(ra.hours*15,5),
            "Declinacao": round(dec.degrees,5),
            "Alt": round(alt.degrees,3),
            "Az": round(az.degrees,3),
            "Paralaxe": None,
            "VelocidadeAngular": vel,
            "Signo": zodiac_name(lon_ecl.degrees),
            "ElementoZodiacal": None,
            "Quadrante": None,
            "ΔDias": None,
            "SeparacaoSol_Sun": sep,
            "Retrogrado": 1 if retr else 0,
        }

        for campo, val in colmap.items():
            cname = f"{P}_{campo}"
            col_i = headers.index(cname) + 1
            ws.cell(r, col_i, val)

    # ---------------------------------------------------------------
    # 4) PRÉ-PROCESSAMENTO ASTROLÓGICO
    # ---------------------------------------------------------------
    for P in PLANETAS:
        lon = planet_lon[P]
        signo = zodiac_name(lon)
        signo_num, elem, qualid = ZODMAP.get(signo, (0,0,0))
        grau_signo = lon % 30
        alt = safe_float(ws.cell(r, headers.index(f"{P}_Alt")+1).value, 0)
        acima = 1 if alt > 0 else 0
        ilum = safe_float(ws.cell(r, headers.index(f"{P}_PercentualIluminado")+1).value, 0)
        ilum_bin = 1 if ilum > 50 else 0
        retro = safe_float(ws.cell(r, headers.index(f"{P}_Retrogrado")+1).value, 0)

        calc = {
            f"PROC_{P}_SignoNum": signo_num,
            f"PROC_{P}_ElementoNum": elem,
            f"PROC_{P}_QualidadeNum": qualid,
            f"PROC_{P}_GrauNoSigno": grau_signo,
            f"PROC_{P}_RetrogradoNum": retro,
            f"PROC_{P}_AcimaHorizonte": acima,
            f"PROC_{P}_IluminacaoBin": ilum_bin
        }

        for cname, val in calc.items():
            col = headers.index(cname)+1
            ws.cell(r, col, val)

    # ---------------------------------------------------------------
    # 5) NUMEROLOGIA
    # ---------------------------------------------------------------
    dia, mes, ano = dt.day, dt.month, dt.year
    caminho = reduce9(dia + mes + reduce9(ano))
    ano_p = reduce9(ano + caminho)
    mes_p = reduce9(mes + ano_p)
    dia_p = reduce9(dia + mes_p)
    uni = reduce9(dia + mes + ano)

    nums = {
        "PROC_Num_CaminhoVida": caminho,
        "PROC_Num_AnoPessoal": ano_p,
        "PROC_Num_MesPessoal": mes_p,
        "PROC_Num_DiaPessoal": dia_p,
        "PROC_Num_UniversalDia": uni
    }
    for cname, val in nums.items():
        ws.cell(r, headers.index(cname)+1, val)

    # ---------------------------------------------------------------
    # 6) CASAS (ASC, MC, DSC, IC)
    # ---------------------------------------------------------------
    gst = t.gmst
    lst = (gst + lon/15) % 24
    asc_deg = (lst*15) % 360
    mc_deg = (lst*15) % 360
    dsc_deg = (asc_deg + 180) % 360
    ic_deg = (mc_deg + 180) % 360

    casas = {
        "ASC": asc_deg,
        "MC": mc_deg,
        "DSC": dsc_deg,
        "IC": ic_deg
    }

    for c, val in casas.items():
        ws.cell(r, headers.index(f"CASA_{c}_Grau")+1, round(val,3))
        ws.cell(r, headers.index(f"CASA_{c}_Signo")+1, zodiac_name(val))

    # CASA DE CADA PLANETA
    for P in PLANETAS:
        casa = int(((planet_lon[P] - asc_deg + 360) % 360) // 30) + 1
        ws.cell(r, headers.index(f"{P}_CasaNum")+1, casa)

    # ---------------------------------------------------------------
    # 7) ASPECTOS ENTRE PLANETAS
    # ---------------------------------------------------------------
    for i in range(len(PLANETAS)):
        for j in range(i+1, len(PLANETAS)):
            A, B = PLANETAS[i], PLANETAS[j]
            ang = angulo_reduzido(planet_lon[A], planet_lon[B])
            ws.cell(r, headers.index(f"ASP_{A}_{B}_Angulo")+1, round(ang,4))

            for asp, alvo in ASPECTS.items():
                orb = orb_default[asp]
                isasp = 1 if abs(ang - alvo) <= orb else 0
                ws.cell(r, headers.index(f"ASP_{A}_{B}_{asp}")+1, isasp)

    # ---------------------------------------------------------------
    # 8) DIGNIDADES
    # ---------------------------------------------------------------
    dignity_sum = 0

    DOMICILIO = {
        'Mercurio':['Gemeos','Virgem'],
        'Venus':['Touro','Libra'],
        'Marte':['Aries','Escorpiao'],
        'Jupiter':['Sagitario','Peixes'],
        'Saturno':['Capricornio','Aquario'],
        'Sol':['Leao'],
        'Lua':['Cancer'],
        'Urano':['Aquario'],
        'Netuno':['Peixes']
    }
    EXALT = {
        'Sol':'Aries','Lua':'Touro','Mercurio':'Virgem','Venus':'Peixes',
        'Marte':'Capricornio','Jupiter':'Cancer','Saturno':'Libra'
    }

    for P in PLANETAS:
        signP = zodiac_name(planet_lon[P])
        score = 0

        dom = DOMICILIO.get(P)
        if dom and signP in dom:
            score += 30

        ex = EXALT.get(P)
        if ex and signP == ex:
            score += 20

        if dom:
            detr = opposite_sign(dom[0])
            if detr == signP:
                score -= 30

        if ex:
            fal = opposite_sign(ex)
            if fal == signP:
                score -= 20

        retro = safe_float(ws.cell(r, headers.index(f"{P}_Retrogrado")+1).value,0)
        if retro == 1:
            score -= 5

        score = max(-50, min(80, score))
        dignity_sum += score

        ws.cell(r, headers.index(f"ADV_{P}_DignityScore")+1, score)

        if score >=40: klass="Fortissimo"
        elif score>=15: klass="Forte"
        elif score>=0: klass="Normal"
        elif score>=-15: klass="Fraco"
        else: klass="Critico"
        ws.cell(r, headers.index(f"ADV_{P}_DignityClass")+1, klass)

    # ---------------------------------------------------------------
    # 9) PARTES ÁRABES
    # ---------------------------------------------------------------
    sun_long = planet_lon["Marte"] * 0  # ignorado, vamos ler real
    try:
        sun_long = obs.observe(sun).apparent().ecliptic_latlon()[1].degrees
    except:
        pass

    moon_long = planet_lon["Lua"]

    try:
        sun_alt = obs.observe(sun).apparent().altaz()[0].degrees
        is_day = sun_alt > 0
    except:
        is_day = True

    asc = asc_deg

    if is_day:
        part_f = (sun_long + moon_long - asc) % 360
    else:
        part_f = (asc + moon_long - sun_long) % 360

    part_sol = (sun_long + moon_long - asc) % 360
    part_lua = (asc + sun_long - moon_long) % 360

    ws.cell(r, headers.index("ADV_PartFortuna_Grau")+1, round(part_f,4))
    ws.cell(r, headers.index("ADV_PartFortuna_Signo")+1, zodiac_name(part_f))
    ws.cell(r, headers.index("ADV_PartSol_Grau")+1, round(part_sol,4))
    ws.cell(r, headers.index("ADV_PartSol_Signo")+1, zodiac_name(part_sol))
    ws.cell(r, headers.index("ADV_PartLua_Grau")+1, round(part_lua,4))
    ws.cell(r, headers.index("ADV_PartLua_Signo")+1, zodiac_name(part_lua))

    # ---------------------------------------------------------------
    # 10) PROGRESSÕES (Y+1,Y+5,Y+10)
    # ---------------------------------------------------------------
    for P in PLANETAS:
        body = eph[PLANET_MAP[P]]
        for y in [1,5,10]:
            try:
                t2 = ts.utc(dt.year+y, dt.month, dt.day, HORA_PADRAO, MINUTO_PADRAO)
                lon_y = body.at(t2).ecliptic_latlon()[1].degrees
            except:
                lon_y = None
            ws.cell(r, headers.index(f"ADV_{P}_Prog_Y{y}_LongEcl")+1, None if lon_y is None else round(lon_y,4))

    # ---------------------------------------------------------------
    # 11) CICLOS SINÓDICOS
    # ---------------------------------------------------------------
    ORB = {
        'Mercurio': 87.97, 'Venus':224.7, 'Lua':27.32, 'Marte':686.98,
        'Jupiter':4332.59,'Saturno':10759.22,'Urano':30688.5,'Netuno':60182.0
    }

    for (A,B) in pairs:
        Pa = ORB.get(A)
        Pb = ORB.get(B)
        ang = angulo_reduzido(planet_lon[A], planet_lon[B])

        ws.cell(r, headers.index(f"ADV_{A}_{B}_Angle")+1, round(ang,4))

        if Pa and Pb:
            syn = abs(1.0 / abs(1.0/Pa - 1.0/Pb))
            phase = (ang/180.0)%1
            ws.cell(r, headers.index(f"ADV_{A}_{B}_SynodicPeriod_days")+1, round(syn,2))
            ws.cell(r, headers.index(f"ADV_{A}_{B}_SynodicPhase_frac")+1, round(phase,4))
        else:
            ws.cell(r, headers.index(f"ADV_{A}_{B}_SynodicPeriod_days")+1, None)
            ws.cell(r, headers.index(f"ADV_{A}_{B}_SynodicPhase_frac")+1, None)

    # ---------------------------------------------------------------
    # 12) ESTADO DO DIA 0–100
    # ---------------------------------------------------------------
    # aspectos
    asp_count = 0
    for h in headers:
        if h.startswith("ASP_") and (
            h.endswith("_Conj") or h.endswith("_Opos") or
            h.endswith("_Quad") or h.endswith("_Tri") or h.endswith("_Sex")
        ):
            v = safe_float(ws.cell(r, headers.index(h)+1).value, 0)
            if v == 1:
                asp_count += 1

    # retro
    retro_c = sum([
        safe_float(ws.cell(r, headers.index(f"{P}_Retrogrado")+1).value,0)
        for P in PLANETAS
    ])

    # numerologia forte?
    num_score = 0
    try:
        cv = int(ws.cell(r, headers.index("PROC_Num_CaminhoVida")+1).value)
        target_deg = ((cv-1)*30)+15
        for P in PLANETAS:
            diff = angulo_reduzido(planet_lon[P], target_deg)
            if diff <= 6:
                num_score += 5
    except:
        pass

    # Estado Dia (ponderado)
    ds = max(-200, min(200, dignity_sum))
    norm_ds = (ds + 200) / 400 * 50
    norm_asp = min(20, asp_count*2)
    norm_num = min(10, num_score)
    retro_pen = -min(15, retro_c*5)

    estado = int(max(0, min(100, round(norm_ds+norm_asp+norm_num+retro_pen))))

    ws.cell(r, headers.index("ADV_AspectsCount")+1, asp_count)
    ws.cell(r, headers.index("ADV_DignitySum")+1, dignity_sum)
    ws.cell(r, headers.index("ADV_RetrogradeCount")+1, retro_c)
    ws.cell(r, headers.index("ADV_NumerologyScore")+1, num_score)
    ws.cell(r, headers.index("ADV_EstadoDia_Score")+1, estado)

# =====================================================================
# SALVAR TUDO
# =====================================================================
wb.save(caminho_saida)
print("\n🌟 BLOCO ÚNICO PADRÃO A FINALIZADO!")
print("💾 Arquivo atualizado:", caminho_saida)
# =====================================================================

















# import os
# from openpyxl import load_workbook

# # ============================================================
# # CONFIGURAÇÃO
# # ============================================================
# pasta = "Dados_mega_formulas"
# arquivo = "TESTES_AGRUPAMENTO.xlsx"

# caminho = os.path.join(pasta, arquivo)
# if not os.path.exists(caminho):
#     raise FileNotFoundError(f"Arquivo não encontrado: {caminho}")

# wb = load_workbook(caminho)

# print("\n🧹 Iniciando varredura e limpeza de colunas duplicadas...\n")


# # ============================================================
# # FUNÇÃO: comparar conteúdo de duas colunas
# # ============================================================
# def colunas_mesmo_conteudo(ws, colA, colB):
#     """
#     Compara conteúdo linha-a-linha entre duas colunas da mesma aba.
#     Retorna True se forem idênticas.
#     """
#     max_row = ws.max_row
#     for r in range(1, max_row + 1):
#         vA = ws.cell(row=r, column=colA).value
#         vB = ws.cell(row=r, column=colB).value
#         if vA != vB:
#             return False
#     return True


# # ============================================================
# # FUNÇÃO PRINCIPAL PARA CADA ABA
# # ============================================================
# def limpar_duplicadas_aba(ws):
#     print(f"📝 Limpando aba: {ws.title}")

#     header_row = ws[1]
#     headers = [str(c.value).strip() if c.value else "" for c in header_row]
#     total_cols = len(headers)

#     removidas = []

#     # ----------------------------------------------------------
#     # 1) Verificação por nome exato (case-sensitive)
#     # ----------------------------------------------------------
#     seen = {}
#     for idx, name in enumerate(headers, start=1):
#         if name in seen:
#             removidas.append((idx, name, "nome exato"))
#         else:
#             seen[name] = idx

#     # ----------------------------------------------------------
#     # 2) Verificação por nome case-insensitive (Lua / LUA / lua)
#     # ----------------------------------------------------------
#     seen_ci = {}
#     for idx, name in enumerate(headers, start=1):
#         lname = name.lower()
#         if lname in seen_ci:
#             removidas.append((idx, name, "nome case-insensitive"))
#         else:
#             seen_ci[lname] = idx

#     # ----------------------------------------------------------
#     # 3) Verificação por conteúdo idêntico
#     # ----------------------------------------------------------
#     for c1 in range(1, total_cols + 1):
#         for c2 in range(c1 + 1, total_cols + 1):
#             # Verificar se ainda existem na aba
#             if c1 > ws.max_column or c2 > ws.max_column:
#                 continue
#             if colunas_mesmo_conteudo(ws, c1, c2):
#                 name1 = ws.cell(row=1, column=c1).value
#                 name2 = ws.cell(row=1, column=c2).value
#                 removidas.append((c2, name2, f"conteúdo idêntico a '{name1}'"))

#     # ----------------------------------------------------------
#     # REMOVER colunas duplicadas (da direita para esquerda)
#     # ----------------------------------------------------------
#     removidas = sorted(removidas, key=lambda x: x[0], reverse=True)
#     removidas_final = []

#     for col, name, motivo in removidas:
#         if col <= ws.max_column:
#             ws.delete_cols(col)
#             removidas_final.append((col, name, motivo))

#     # ----------------------------------------------------------
#     # RELATÓRIO
#     # ----------------------------------------------------------
#     if removidas_final:
#         print(f"   → {len(removidas_final)} colunas removidas:")
#         for col, name, motivo in removidas_final:
#             print(f"      🔥 Removida Coluna {col}: '{name}' — Motivo: {motivo}")
#     else:
#         print("   ✔ Nenhuma coluna duplicada encontrada.")

#     print()


# # ============================================================
# # EXECUÇÃO EM TODAS AS ABAS
# # ============================================================
# for sheetname in wb.sheetnames:
#     ws = wb[sheetname]
#     limpar_duplicadas_aba(ws)

# # ============================================================
# # SALVAR RESULTADO
# # ============================================================
# wb.save(caminho)

# print("\n✨ Finalizado! Todas as abas foram limpas de colunas duplicadas.")
# print("📁 Arquivo salvo em:", caminho)





























import os
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import PatternFill
from copy import copy

# --- Configuração ---
pasta = 'Dados_mega_formulas'
arquivo = 'TESTES_AGRUPAMENTO.xlsx'
aba_agrup = 'Analise_Agrupamento'
aba_compl = 'Dados_Completos'
colunas_rh = ['A1_RH0', 'A1_RH1', 'A1_RH2', 'A1_RH3', 'A1_RH4', 'A1_RH5']
concurso_referencia = 2927
fill_verde = PatternFill(start_color="C7EA46", end_color="C7EA46", fill_type="solid")
fill_amarelo = PatternFill(start_color="FFFF00", end_color="FFFF00", fill_type="solid")
tol = 1e-9

caminho = os.path.join(pasta, arquivo)
if not os.path.exists(caminho):
    raise FileNotFoundError(f"Arquivo não encontrado: {caminho}")

wb = load_workbook(caminho)
if aba_agrup not in wb.sheetnames or aba_compl not in wb.sheetnames:
    raise KeyError(f"Abas esperadas não encontradas. Preciso de '{aba_agrup}' e '{aba_compl}'.")

ws_agr = wb[aba_agrup]
ws_comp = wb[aba_compl]

# Cabeçalhos
headers_comp = [str(cell.value) if cell.value is not None else "" for cell in ws_comp[1]]
headers_agr = [str(cell.value) if cell.value is not None else "" for cell in ws_agr[1]]

# verificar colunas RH na aba completa
for rh in colunas_rh:
    if rh not in headers_comp:
        raise KeyError(f"Coluna RH '{rh}' não encontrada em {aba_compl}.")

# map concurso -> row na aba Dados_Completos
concurso_para_row = {}
for r in range(2, ws_comp.max_row + 1):
    v = ws_comp.cell(row=r, column=1).value
    try:
        num = int(float(str(v).replace(',', '.')))
    except Exception:
        continue
    concurso_para_row[num] = r

# função segura para extrair float de célula (trata vírgula)
def cell_to_float_val(v):
    if v is None:
        return float('nan')
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip()
    if ',' in s and '.' not in s:
        s = s.replace(',', '.')
    s = s.replace(' ', '')
    try:
        return float(s)
    except Exception:
        return float('nan')

# localizar linha do concurso_referencia em Dados_Completos e extrair alvos por coluna RH
row_ref = concurso_para_row.get(concurso_referencia)
if not row_ref:
    raise ValueError(f"Concurso {concurso_referencia} não encontrado em {aba_compl}.")

alvos = {}
for rh in colunas_rh:
    col_idx = headers_comp.index(rh) + 1
    val = ws_comp.cell(row=row_ref, column=col_idx).value
    alvos[rh] = cell_to_float_val(val)

print("Alvos extraídos do concurso", concurso_referencia, ":", alvos)

# índice coluna alvo na aba Agrupamento (usar nomes das colunas da aba Agrupamento)
for rh in colunas_rh:
    if rh not in headers_agr:
        raise KeyError(f"Coluna {rh} não encontrada em {aba_agrup}.")

# para cada coluna RH, construir lista de concursos alvo a partir da aba Analise_Agrupamento
# (ou seja, linhas onde aquela coluna na aba de agrupamento tem o valor igual ao alvo)
concursos_por_rh = {rh: [] for rh in colunas_rh}
for r in range(2, ws_agr.max_row + 1):
    # obter número do concurso na aba Agrupamento (primeira coluna)
    ccell = ws_agr.cell(row=r, column=1).value
    try:
        concurso_num = int(float(str(ccell).replace(',', '.')))
    except Exception:
        continue
    # para cada col RH, verificar valor na linha r da aba Agrupamento
    for rh in colunas_rh:
        col_idx_agr = headers_agr.index(rh) + 1
        v = cell_to_float_val(ws_agr.cell(row=r, column=col_idx_agr).value)
        if not pd.isna(v) and abs(v - alvos[rh]) <= tol:
            concursos_por_rh[rh].append(concurso_num)

# deixar únicos e ordenados
for rh in colunas_rh:
    concursos_por_rh[rh] = sorted(dict.fromkeys(concursos_por_rh[rh]))

# Processar cada coluna RH: criar aba e copiar linhas (anterior + atual) vindas de Dados_Completos
from openpyxl.utils import get_column_letter

for rh in colunas_rh:
    lista_conc = concursos_por_rh[rh]
    aba_saida = f"{rh}"
    # remover aba existente
    if aba_saida in wb.sheetnames:
        wb.remove(wb[aba_saida])
    ws_out = wb.create_sheet(title=aba_saida)

    # copiar cabeçalho de Dados_Completos
    for c_idx, h in enumerate(headers_comp, start=1):
        cell_in = ws_comp.cell(row=1, column=c_idx)
        cell_out = ws_out.cell(row=1, column=c_idx, value=cell_in.value)
        if cell_in.has_style:
            cell_out.font = copy(cell_in.font)
            cell_out.fill = copy(cell_in.fill)
            cell_out.border = copy(cell_in.border)
            cell_out.alignment = copy(cell_in.alignment)
            cell_out.number_format = cell_in.number_format

    rows_to_write = []
    for c in lista_conc:
        r_prev = concurso_para_row.get(c - 1)
        r_curr = concurso_para_row.get(c)
        if r_prev:
            rows_to_write.append((r_prev, 'anterior', c))
        if r_curr:
            rows_to_write.append((r_curr, 'atual', c))

    # remover duplicatas mantendo ordem
    seen = set()
    ordered = []
    for tpl in rows_to_write:
        if tpl[0] not in seen:
            ordered.append(tpl)
            seen.add(tpl[0])

    # escrever linhas com estilos e aplicar pinturas
    linha_saida = 2
    for row_num, tipo, concurso_rel in ordered:
        for c_idx in range(1, ws_comp.max_column + 1):
            cell_in = ws_comp.cell(row=row_num, column=c_idx)
            cell_out = ws_out.cell(row=linha_saida, column=c_idx, value=cell_in.value)
            if cell_in.has_style:
                cell_out.font = copy(cell_in.font)
                cell_out.fill = copy(cell_in.fill)
                cell_out.border = copy(cell_in.border)
                cell_out.alignment = copy(cell_in.alignment)
                cell_out.number_format = cell_in.number_format
        # aplicar pintura extra: anterior -> RH em amarelo; atual -> apenas RH igual ao alvo em verde
        if tipo == 'anterior':
            for rhc in colunas_rh:
                col_idx_comp = headers_comp.index(rhc) + 1
                ws_out.cell(row=linha_saida, column=col_idx_comp).fill = fill_amarelo
        else:  # atual
            for rhc in colunas_rh:
                col_idx_comp = headers_comp.index(rhc) + 1
                val_cell = ws_out.cell(row=linha_saida, column=col_idx_comp).value
                v = cell_to_float_val(val_cell)
                if not pd.isna(v) and abs(v - alvos[rh]) <= tol:
                    ws_out.cell(row=linha_saida, column=col_idx_comp).fill = fill_verde
        linha_saida += 1

    # ajuste simples de larguras
    for i in range(1, ws_out.max_column + 1):
        max_len = 0
        col_letter = get_column_letter(i)
        for cell in ws_out[col_letter]:
            if cell.value:
                l = len(str(cell.value))
                if l > max_len:
                    max_len = l
        ws_out.column_dimensions[col_letter].width = (max_len + 2 if max_len > 0 else 10)

    print(f"Aba '{aba_saida}': concursos encontrados {len(lista_conc)}, linhas escritas {linha_saida-2}")

# salvar workbook
wb.save(caminho)
print("Processo concluído. Arquivo atualizado:", caminho)


import pandas as pd

# 1️⃣ Carregar a planilha
df = pd.read_excel("Dados_mega_formulas/TESTES_AGRUPAMENTO.xlsx", sheet_name="Dados_Completos")



# 2️⃣ Filtrar registros onde A1_RH0 e A1_RH5 = -5.5
df_05_0 = df[df["A1_RH0"] == -5.5]
df_05_5 = df[df["A1_RH5"] == -5.5]

# 3️⃣ Variáveis de contexto
context_vars = [
    "FaseDaLua",
    "DistanciaLua_km",
    "PercentualIluminado",
    "SignoSolar",
    "ElementoZodiacal",
    "DiaDaSemana",
    "ΔDias",
    "Valor_Acumulado",
    "Valor_Arrecadado"
]

# 4️⃣ Função para calcular médias e modas
def contexto_medio(df_subset):
    stats = {}
    for col in context_vars:
        if col in df_subset.columns:
            if pd.api.types.is_numeric_dtype(df_subset[col]):
                stats[col] = round(df_subset[col].mean(), 2)
            else:
                stats[col] = df_subset[col].mode()[0] if not df_subset[col].mode().empty else None
    return stats

# 5️⃣ Gerar os contextos médios
context_0 = contexto_medio(df_05_0)
context_5 = contexto_medio(df_05_5)

# 6️⃣ Comparar os dois contextos
print("\n📊 Contexto médio A1_RH0 = -5.5:")
print(context_0)

print("\n📊 Contexto médio A1_RH5 = -5.5:")
print(context_5)

