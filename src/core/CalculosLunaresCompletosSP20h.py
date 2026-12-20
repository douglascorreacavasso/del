# CalculosLunaresCompletosSP20h.py

# pip install skyfield pandas openpyxl pytz

from skyfield.api import load, Topos
from skyfield.almanac import moon_phase
import pandas as pd
from datetime import datetime, timedelta
import pytz
import os
import math
import logging

# --- Configurações de Logging ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s: %(message)s')

# --- Configurações Iniciais ---
TZ = pytz.timezone("America/Sao_Paulo")
ts = load.timescale()
eph = load('de421.bsp')
earth, moon, sun = eph['earth'], eph['moon'], eph['sun']
location = earth + Topos(latitude_degrees=-23.5505, longitude_degrees=-46.6333)

DATA_INICIO_CALCULO = 1996
DATA_FIM_CALCULO = 2030
HORA_CALCULO = 20  # 20h local

# Caminho do arquivo de saída
PASTA_DADOS_LUA = "dados_lua"
ARQUIVO_DADOS_LUA = os.path.join(PASTA_DADOS_LUA, "lua_sp_completa_1996-2030.xlsx")

# Nomes dos signos do zodíaco
signos = ['Áries', 'Touro', 'Gêmeos', 'Câncer', 'Leão', 'Virgem',
          'Libra', 'Escorpião', 'Sagitário', 'Capricórnio', 'Aquário', 'Peixes']

def calc_lua(dt_local):
    """
    Calcula os dados astronômicos da Lua para uma determinada data e hora local.
    Adiciona novos campos como 'Dist. Terra-Lua (km)', 'Fase Lunar Detalhada',
    'Idade da Lua (dias)', 'Ascensão Reta Lua (h)', 'Declinação Lua (deg)'.
    """
    dt_utc = dt_local.astimezone(pytz.utc)
    t = ts.utc(dt_utc.year, dt_utc.month, dt_utc.day, dt_utc.hour)

    obs = location.at(t)
    astrom = obs.observe(moon).apparent()
    alt, az, distance = astrom.altaz()

    # Ascensão reta e Declinação
    ra, dec, _ = astrom.radec()

    # Coordenadas eclípticas
    ecl = astrom.ecliptic_latlon()
    ecl_lat = ecl[0].degrees
    ecl_lon = ecl[1].degrees

    # Paralaxe horizontal
    # Raio da Terra equatorial médio em km (aproximado)
    earth_radius_km = 6378.137
    parallax = math.degrees(math.asin(earth_radius_km / distance.km))

    # Tempo sideral local
    # Longitude de São Paulo em graus (-46.6333)
    lst = t.gast * 15 + -46.6333
    lst = lst % 360

    # Perigeu/apogeu simplificado (distância média da Lua à Terra)
    media_dist_lua_terra = 384400  # km
    estado_orbital = 'Perigeu' if distance.km < media_dist_lua_terra else 'Apogeu'

    # Fase e iluminação
    fase_angulo = moon_phase(eph, t).degrees
    iluminacao = round((1 - math.cos(math.radians(fase_angulo))) / 2 * 100, 2)

    # Nome da fase lunar detalhada
    if 337.5 <= fase_angulo < 360 or 0 <= fase_angulo < 22.5:
        fase_nome = 'Lua Nova'
    elif 22.5 <= fase_angulo < 67.5:
        fase_nome = 'Crescente Côncava' # Waxing Crescent
    elif 67.5 <= fase_angulo < 112.5:
        fase_nome = 'Quarto Crescente' # First Quarter
    elif 112.5 <= fase_angulo < 157.5:
        fase_nome = 'Crescente Convexa' # Waxing Gibbous
    elif 157.5 <= fase_angulo < 202.5:
        fase_nome = 'Lua Cheia' # Full Moon
    elif 202.5 <= fase_angulo < 247.5:
        fase_nome = 'Minguante Convexa' # Waning Gibbous
    elif 247.5 <= fase_angulo < 292.5:
        fase_nome = 'Quarto Minguante' # Last Quarter
    elif 292.5 <= fase_angulo < 337.5:
        fase_nome = 'Minguante Côncava' # Waning Crescent
    else:
        fase_nome = 'Fase Desconhecida'

    # Signo lunar (baseado na longitude eclíptica)
    signo = signos[int(ecl_lon // 30) % 12]

    # Nodo norte (simplificado, para um valor mais dinâmico, exigiria cálculos mais complexos)
    # Para um valor mais preciso, seria necessário calcular a posição dos nodos lunares.
    # Por simplicidade, mantemos um placeholder ou uma estimativa.
    # Exemplo de placeholder:
    nodo_norte = "Variável (requer cálculo avançado)"

    # Distância angular Sol-Lua
    astro_sol = obs.observe(sun).apparent()
    separacao_sol_lua = astrom.separation_from(astro_sol)

    # Velocidade angular da Lua (estimada em 1h)
    t_futuro = ts.utc(dt_utc.year, dt_utc.month, dt_utc.day, dt_utc.hour + 1)
    astrom_futuro = location.at(t_futuro).observe(moon).apparent()
    velocidade_angular = astrom.separation_from(astrom_futuro).degrees

    # Idade da Lua (dias desde a Lua Nova)
    # A fase_angulo em graus / 360 * 29.53 (ciclo sinódico médio)
    idade_lua_dias = (fase_angulo / 360) * 29.530588
    
    return {
        'Data': dt_local.strftime('%Y-%m-%d'),
        'Hora': dt_local.strftime('%H:%M'),
        'Altitude (°)': round(alt.degrees, 2),
        'Azimute (°)': round(az.degrees, 2),
        'Distância (km)': round(distance.km, 2),
        'Dist. Terra-Lua (km)': round(distance.km, 2), # Campo adicional
        'Declinação (°)': round(dec.degrees, 2),
        'Ascensão Reta (°)': round(ra.hours * 15, 2),
        'Ascensão Reta Lua (h)': round(ra.hours, 2), # Campo adicional
        'Declinação Lua (deg)': round(dec.degrees, 2), # Campo adicional
        'Ecl. Longitude (°)': round(ecl_lon, 2),
        'Ecl. Latitude (°)': round(ecl_lat, 2),
        'Paralaxe Horizontal (°)': round(parallax, 2),
        'Tempo Sideral Local (°)': round(lst, 2),
        'Dist. Sol-Lua (°)': round(separacao_sol_lua.degrees, 2),
        'Vel. Angular Lua (°/h)': round(velocidade_angular, 2),
        'Estado Orbital': estado_orbital,
        'Fase (°)': round(fase_angulo, 2),
        'Fase Lunar Detalhada': fase_nome, # Campo adicional
        'Iluminação (%)': iluminacao,
        'Fase Nome': fase_nome, # Mantido para compatibilidade, mas 'Fase Lunar Detalhada' é mais preciso
        'Idade da Lua (dias)': round(idade_lua_dias, 2), # Campo adicional
        'Signo Lua': signo,
        'Nodo Norte': nodo_norte
    }

def verificar_e_gerar_dados_lua():
    """
    Verifica se o arquivo de dados da lua existe e está atualizado.
    Se não estiver, gera os dados e os salva.
    """
    os.makedirs(PASTA_DADOS_LUA, exist_ok=True)

    if os.path.exists(ARQUIVO_DADOS_LUA):
        try:
            df_existente = pd.read_excel(ARQUIVO_DADOS_LUA)
            if not df_existente.empty and 'Data' in df_existente.columns:
                df_existente['Data'] = pd.to_datetime(df_existente['Data'])
                ultima_data = df_existente['Data'].max()
                # Verifica se a última data no arquivo existente é igual ou posterior ao DATA_FIM_CALCULO
                if ultima_data.year >= DATA_FIM_CALCULO:
                    logging.info(f"✅ Dados de fases da lua já existentes e válidos até {DATA_FIM_CALCULO}, pulando geração.")
                    return True
                else:
                    logging.warning(f"⚠️ Dados de fases da lua existentes, mas não atualizados até {DATA_FIM_CALCULO}. Regenerando.")
            else:
                logging.warning("⚠️ Arquivo de dados de fases da lua existente, mas vazio ou corrompido. Regenerando.")
        except Exception as e:
            logging.error(f"❌ Erro ao carregar ou validar o arquivo de dados de fases da lua: {e}. Regenerando.")
    else:
        logging.info("⏳ Arquivo de dados de fases da lua não encontrado. Gerando novo arquivo...")

    # Se chegamos aqui, precisamos gerar os dados
    logging.info(f"⏳ Gerando dados de fases da lua de {DATA_INICIO_CALCULO} a {DATA_FIM_CALCULO}...")
    
    datas = []
    for ano in range(DATA_INICIO_CALCULO, DATA_FIM_CALCULO + 1):
        for mes in range(1, 13):
            # Calcula o número de dias no mês corretamente
            if mes == 12:
                dias_mes = 31
            else:
                dias_mes = (datetime(ano, mes + 1, 1) - timedelta(days=1)).day
            
            for dia in range(1, dias_mes + 1):
                try:
                    dt = TZ.localize(datetime(ano, mes, dia, HORA_CALCULO))
                    datas.append(dt)
                except ValueError:
                    # Ignora datas inválidas (ex: 30 de fevereiro)
                    pass

    logging.info(f"⏳ Processando {len(datas)} dias para cálculos lunares...")
    resultados = [calc_lua(dt) for dt in datas]

    df_novo = pd.DataFrame(resultados)
    try:
        df_novo.to_excel(ARQUIVO_DADOS_LUA, index=False)
        logging.info(f"✅ Excel de dados de fases da lua gerado com sucesso em: {ARQUIVO_DADOS_LUA}")
        return True
    except Exception as e:
        logging.error(f"❌ Erro ao salvar o arquivo Excel de dados de fases da lua: {e}")
        return False

def main():
    """
    Função principal para execução do módulo de cálculos lunares.
    """
    logging.info("\n" + "="*70)
    logging.info("🌕 Etapa: Cálculos Lunares Avançados (Otimizado)")
    logging.info("="*70 + "\n")
    
    if verificar_e_gerar_dados_lua():
        logging.info("✔️ Processo de dados lunares concluído.")
    else:
        logging.error("❌ Falha no processo de dados lunares.")

if __name__ == "__main__":
    main()
