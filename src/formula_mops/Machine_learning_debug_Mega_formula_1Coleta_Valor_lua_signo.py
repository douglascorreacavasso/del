"""
ColetorMegaSena_v2_FINAL.py
Versão final solicitada pelo usuário: Coletor (A), Enriquecedor (B) e Exportador (C)
Inclui:
- Retry automático com backoff e logging (erros_api.log)
- Detecção de faltantes e segunda varredura
- Mapeamento dos 365 dias (DiaEspecialAno) a partir do CSV fornecido
- Cálculo de features temporais (paridade, 5º dia útil, black friday, etc.)
- Exportador que salva Excel com 2 abas (Visual, ML) e ajusta largura das colunas
- Resumo em TXT com análise de ausentes
"""

import os
import time
import math
import traceback
import logging
import textwrap
from datetime import datetime, date, timedelta
from typing import Optional, Dict, Any, List

import pandas as pd
import requests
import holidays
from openpyxl.utils import get_column_letter

# ----------------------- Configurações -----------------------

BASE_FOLDER = 'dados_sena'
DATA_FILE = os.path.join(BASE_FOLDER, 'saida_tratada.xlsx')
OUTPUT_DIR = "Dados_mega_formulas"
CACHE_PATH = os.path.join(OUTPUT_DIR, "cache_coletas.xlsx")
BASE_PATH = os.path.join(OUTPUT_DIR, "mega_formulas.xlsx")
SHEET_NAME = "MegasenaEpreCal"
EXCEL_FINAL = os.path.join(OUTPUT_DIR, "Valores_P_Concurso&Datas.xlsx")
RESUMO_TXT = os.path.join(OUTPUT_DIR, "resumo_enriquecimento.txt")
LOG_FILE = os.path.join(OUTPUT_DIR, "erros_api.log")
CAIXA_API_BASE = "https://servicebus2.caixa.gov.br/portaldeloterias/api/megasena"
BACKOFF_BASE = 1.5
MAX_RETRIES = 3

# Inicializa logger
os.makedirs(OUTPUT_DIR, exist_ok=True)
logging.basicConfig(filename=LOG_FILE, level=logging.INFO,
                    format="%(asctime)s %(levelname)s: %(message)s", datefmt="%Y-%m-%d %H:%M:%S")

# Feriados Brasil (biblioteca python-holidays)
FERIADOS_BR = holidays.Brazil(years=range(1900, 2100))

# ----------------------- Lista completa de dias especiais (CSV fornecido) -----------------------
# Vou armazenar o CSV original em uma string e parsear para um dicionário dia->descrição.
DIAS_ESPECIAIS_CSV = r"""Dia e Mês,Dia Especial / Data Comemorativa
01 de Janeiro,Confraternização Universal (Ano Novo)
02 de Janeiro,Dia do Doador de Sangue
03 de Janeiro,Dia Nacional da Inovação
04 de Janeiro,Dia Mundial do Braille
05 de Janeiro,Dia Nacional da Tipografia
06 de Janeiro,Dia de Reis
07 de Janeiro,Dia da Liberdade de Cultos
08 de Janeiro,Dia do Fotógrafo
09 de Janeiro,Dia do Astronauta
10 de Janeiro,Dia da Criação da Primeira Zona Franca do Brasil (Manaus)
11 de Janeiro,Dia do Controle da Poluição por Agrotóxicos
12 de Janeiro,Dia do Empresário Contábil
13 de Janeiro,Dia Internacional do Chapéu
14 de Janeiro,Dia do Treinador de Futebol
15 de Janeiro,Dia Mundial do Compositor
16 de Janeiro,Dia do Cortador de Cana-de-Açúcar
17 de Janeiro,Dia dos Tribunais de Contas do Brasil
18 de Janeiro,Dia Internacional do Riso
19 de Janeiro,Dia do Cabeleireiro e Dia do Passista
20 de Janeiro,Dia Nacional do Fusca
21 de Janeiro,Dia Nacional de Combate à Intolerância Religiosa
22 de Janeiro,Dia Internacional do Patinador
23 de Janeiro,Dia Internacional da Medicina Integrativa
24 de Janeiro,Dia Nacional do Aposentado e Dia da Previdência Social
25 de Janeiro,Aniversário da Cidade de São Paulo
26 de Janeiro,Dia da Gula
27 de Janeiro,Dia Internacional em Memória das Vítimas do Holocausto
28 de Janeiro,Dia Internacional da Proteção de Dados
29 de Janeiro,Dia Nacional da Visibilidade Trans
30 de Janeiro,Dia da Saudade
31 de Janeiro,Dia do Engenheiro Ambiental
01 de Fevereiro,Dia do Publicitário
02 de Fevereiro,Dia de Iemanjá
03 de Fevereiro,Dia da Navegação no Rio São Francisco
04 de Fevereiro,Dia Mundial do Câncer
05 de Fevereiro,Dia Nacional da Mamografia
06 de Fevereiro,Dia Internacional da Tolerância Zero à Mutilação Genital Feminina
07 de Fevereiro,Dia Nacional do Gráfico
08 de Fevereiro,Dia da Cabeleira
09 de Fevereiro,Dia do Frevo
10 de Fevereiro,Dia Mundial das Leguminosas
11 de Fevereiro,Dia do Zelador
12 de Fevereiro,Dia do Livro Didático
13 de Fevereiro,Dia Mundial do Rádio
14 de Fevereiro,Dia Internacional da Doação de Livros
15 de Fevereiro,Dia Mundial do Hipopótamo
16 de Fevereiro,Dia do Repórter
17 de Fevereiro,Dia Mundial do Gato
18 de Fevereiro,Dia Nacional de Combate ao Alcoolismo
19 de Fevereiro,Dia do Esportista
20 de Fevereiro,Dia Nacional de Combate às Drogas e ao Alcoolismo
21 de Fevereiro,Dia Internacional da Língua Materna
22 de Fevereiro,Dia do Auxiliar de Serviços Gerais
23 de Fevereiro,Dia Nacional do Rotary
24 de Fevereiro,Promulgação da Primeira Constituição Republicana
25 de Fevereiro,Dia da Criação do Ministério das Comunicações
26 de Fevereiro,Dia do Comediante
27 de Fevereiro,Dia Nacional do Livro Didático
28 de Fevereiro,Dia da Ressaca
29 de Fevereiro,Dia do Salto (em anos bissextos)
01 de Março,Aniversário da Cidade do Rio de Janeiro
02 de Março,Dia Nacional do Turismo
03 de Março,Dia Mundial da Vida Selvagem
04 de Março,Dia Mundial da Oração
05 de Março,Dia Nacional da Música Clássica
06 de Março,Dia Internacional do Optometrista
07 de Março,Dia do Fuzileiro Naval
08 de Março,Dia Internacional da Mulher
09 de Março,Dia Mundial do DJ
10 de Março,Dia do Telefone
11 de Março,Dia do Cerealista
12 de Março,Dia do Bibliotecário
13 de Março,Dia Nacional da Luta contra a Endometriose
14 de Março,Dia Nacional dos Animais
15 de Março,Dia Mundial do Consumidor
16 de Março,Dia Nacional do Ouvidor
17 de Março,Dia Internacional de São Patrício (St. Patrick's Day)
18 de Março,Dia Nacional da Imigração Judaica
19 de Março,Dia do Carpinteiro e do Marceneiro / Dia de São José
20 de Março,Início do Outono / Dia Internacional da Felicidade
21 de Março,Dia Internacional Contra a Discriminação Racial
22 de Março,Dia Mundial da Água
23 de Março,Dia Mundial da Meteorologia
24 de Março,Dia Mundial de Combate à Tuberculose
25 de Março,Dia da Constituição
26 de Março,Dia do Mercosul
27 de Março,Dia Mundial do Teatro
28 de Março,Dia do Revisor
29 de Março,Aniversário da Cidade de Salvador
30 de Março,Dia Mundial do Transtorno Bipolar
31 de Março,Dia da Saúde e Nutrição
01 de Abril,Dia da Mentira (Dia Mundial da Diversão)
02 de Abril,Dia Mundial da Conscientização do Autismo
03 de Abril,Dia do Atuário
04 de Abril,Dia Nacional do Parkinsoniano
05 de Abril,Dia dos Filhos
06 de Abril,Dia Mundial da Atividade Física
07 de Abril,Dia Mundial da Saúde
08 de Abril,Dia Mundial de Combate ao Câncer
09 de Abril,Dia Nacional da Biblioteca
10 de Abril,Dia da Engenharia Militar
11 de Abril,Dia do Hino Nacional Brasileiro
12 de Abril,Dia do Cosmonauta / Dia do Voo Espacial Humano
13 de Abril,Dia do Beijo
14 de Abril,Dia Mundial do Café
15 de Abril,Dia Mundial do Desenhista
16 de Abril,Dia Mundial da Voz
17 de Abril,Dia Mundial do Livro Infantil
18 de Abril,Dia Nacional do Livro Infantil
19 de Abril,Dia dos Povos Indígenas (Dia do Índio)
20 de Abril,Dia do Disco
21 de Abril,Dia de Tiradentes
22 de Abril,Dia do Descobrimento do Brasil / Dia da Terra
23 de Abril,Dia Mundial do Livro e do Direito de Autor
24 de Abril,Dia Nacional da Libras (Língua Brasileira de Sinais)
25 de Abril,Dia Mundial do DNA
26 de Abril,Dia Nacional de Prevenção e Combate à Hipertensão
27 de Abril,Dia da Empregada Doméstica
28 de Abril,Dia Mundial da Segurança e Saúde no Trabalho
29 de Abril,Dia Internacional da Dança
30 de Abril,Dia Nacional da Mulher
01 de Maio,Dia Mundial do Trabalho
02 de Maio,Dia Nacional da Ética
03 de Maio,Dia do Sol
04 de Maio,Dia do Star Wars (May the 4th Be With You)
05 de Maio,Dia Nacional das Comunicações
06 de Maio,Dia Nacional da Matemática
07 de Maio,Dia Mundial da Astronomia
08 de Maio,Dia Nacional do Turismo
09 de Maio,Dia da Europa
10 de Maio,Dia da Cozinheira
11 de Maio,"Dia das Mães (Data móvel, mas dia comum é Dia Nacional do Barbeiro)"
12 de Maio,Dia Internacional da Enfermagem
13 de Maio,Dia da Abolição da Escravidão
14 de Maio,Dia Internacional da Família
15 de Maio,Dia Internacional do Gari
16 de Maio,Dia do Gari
17 de Maio,"Dia Internacional Contra a Homofobia, a Transfobia e a Bifobia"
18 de Maio,Dia Nacional da Luta Antimanicomial
19 de Maio,Dia do Físico
20 de Maio,Dia do Pedagogo
21 de Maio,Dia Mundial da Diversidade Cultural para o Diálogo e o Desenvolvimento
22 de Maio,Dia do Abraço
23 de Maio,Dia Mundial da Tartaruga
24 de Maio,Dia Nacional do Café
25 de Maio,Dia da Indústria
26 de Maio,Dia Nacional do Combate ao Glaucoma
27 de Maio,Dia Nacional da Mata Atlântica
28 de Maio,Dia Internacional de Luta pela Saúde da Mulher
29 de Maio,Dia do Geógrafo
30 de Maio,Dia do Decorador
31 de Maio,Dia Mundial Sem Tabaco
01 de Junho,Dia Nacional da Imprensa
02 de Junho,Dia Internacional da Prostituta
03 de Junho,Dia Mundial da Bicicleta
04 de Junho,Dia Internacional das Crianças Vítimas de Agressão
05 de Junho,Dia Mundial do Meio Ambiente
06 de Junho,Dia Nacional do Teste do Pezinho
07 de Junho,Dia Nacional da Liberdade de Imprensa
08 de Junho,Dia Mundial dos Oceanos
09 de Junho,Dia do Porteiro
10 de Junho,Dia da Língua Portuguesa
11 de Junho,Dia da Marinha Brasileira
12 de Junho,Dia dos Namorados
13 de Junho,Dia de Santo Antônio
14 de Junho,Dia Mundial do Doador de Sangue
15 de Junho,Dia Mundial de Conscientização da Violência contra a Pessoa Idosa
16 de Junho,Dia do Pescador
17 de Junho,Dia Mundial de Combate à Desertificação
18 de Junho,Dia da Imigração Japonesa
19 de Junho,Dia do Cinema Brasileiro
20 de Junho,Dia Mundial do Refugiado
21 de Junho,Início do Inverno
22 de Junho,Dia do Aeroporto
23 de Junho,Dia Olímpico
24 de Junho,Dia de São João
25 de Junho,Dia do Imigrante
26 de Junho,Dia Internacional contra o Abuso e o Tráfico Ilícito de Drogas
27 de Junho,Dia Nacional do Desenvolvimento Sustentável
28 de Junho,Dia Internacional do Orgulho LGBTQIA+
29 de Junho,Dia do Pescador
30 de Junho,Dia Nacional do Bumba Meu Boi
01 de Julho,Dia Internacional do Cooperativismo
02 de Julho,Dia do Hospital
03 de Julho,Dia Nacional de Combate à Pobreza
04 de Julho,Dia da Independência dos EUA
05 de Julho,Dia Mundial da Capoeira
06 de Julho,Dia Mundial das Zoonoses
07 de Julho,Dia Mundial do Chocolate
08 de Julho,Dia Nacional do Panificador
09 de Julho,Dia da Revolução Constitucionalista de 1932 (Feriado em SP)
10 de Julho,Dia da Pizza
11 de Julho,Dia Mundial da População
12 de Julho,Dia do Engenheiro Florestal
13 de Julho,Dia Mundial do Rock
14 de Julho,Dia do Propagandista de Laboratório
15 de Julho,Dia Nacional do Homem
16 de Julho,Dia do Comerciante
17 de Julho,Dia de Proteção às Florestas
18 de Julho,Dia Internacional de Nelson Mandela
19 de Julho,Dia Nacional do Futebol
20 de Julho,Dia do Amigo e Internacional da Amizade
21 de Julho,Dia do Garimpeiro
22 de Julho,Dia do Cantor Lírico
23 de Julho,Dia do Guarda Rodoviário
24 de Julho,Dia do Suco
25 de Julho,Dia do Escritor
26 de Julho,Dia dos Avós
27 de Julho,Dia do Pediatra
28 de Julho,Dia do Agricultor
29 de Julho,Dia da Cultura do Nordeste
30 de Julho,Dia Internacional da Amizade (ONU)
31 de Julho,Dia Nacional do Orgasmo
01 de Agosto,Dia Nacional do Selo
02 de Agosto,Dia Nacional do Acampamento
03 de Agosto,Dia do Capoeirista
04 de Agosto,Dia do Sacerdote
05 de Agosto,Dia Nacional da Saúde
06 de Agosto,Dia Nacional dos Profissionais da Educação
07 de Agosto,Dia Nacional do Documentário
08 de Agosto,Dia Nacional de Combate ao Colesterol
09 de Agosto,Dia Internacional dos Povos Indígenas
10 de Agosto,Dia dos Pais (Data móvel)
11 de Agosto,Dia do Advogado e Dia do Estudante
12 de Agosto,Dia Nacional das Artes
13 de Agosto,Dia do Canhoto
14 de Agosto,Dia do Combate à Poluição
15 de Agosto,Assunção de Nossa Senhora (Feriado em algumas cidades)
16 de Agosto,Dia do Filósofo
17 de Agosto,Dia do Patrimônio Histórico Nacional
18 de Agosto,Dia do Estagiário
19 de Agosto,Dia Nacional do Ciclista
20 de Agosto,Dia do Maçom
21 de Agosto,Dia da Habitação
22 de Agosto,Dia do Folclore
23 de Agosto,Dia da Injustiça
24 de Agosto,Dia da Infância
25 de Agosto,Dia do Soldado
26 de Agosto,Dia Internacional da Igualdade da Mulher
27 de Agosto,Dia do Psicólogo
28 de Agosto,Dia Nacional do Voluntariado
29 de Agosto,Dia Nacional da Visibilidade Lésbica
30 de Agosto,Dia Nacional do Perdão
31 de Agosto,Dia do Nutricionista
01 de Setembro,Dia do Profissional de Educação Física
02 de Setembro,Dia do Repórter Fotográfico
03 de Setembro,Dia do Biólogo
04 de Setembro,Dia Internacional do Taekwondo
05 de Setembro,Dia da Amazônia
06 de Setembro,Dia do Alfaiate
07 de Setembro,Independência do Brasil
08 de Setembro,Dia Mundial da Alfabetização
09 de Setembro,Dia do Administrador
10 de Setembro,Dia Mundial de Prevenção ao Suicídio
11 de Setembro,Dia Nacional do Cerrado
12 de Setembro,Dia Nacional da Recreação
13 de Setembro,Dia Nacional da Cachaça
14 de Setembro,Dia da Exposição
15 de Setembro,Dia do Cliente
16 de Setembro,Dia Internacional para a Preservação da Camada de Ozônio
17 de Setembro,Dia Mundial da Segurança do Paciente
18 de Setembro,Dia dos Símbolos Nacionais
19 de Setembro,Dia Nacional do Teatro
20 de Setembro,Dia do Funcionário Municipal
21 de Setembro,Dia da Árvore / Dia Nacional de Luta da Pessoa com Deficiência
22 de Setembro,Dia Mundial Sem Carro
23 de Setembro,Início da Primavera
24 de Setembro,Dia do Mototaxista
25 de Setembro,Dia Nacional do Trânsito
26 de Setembro,Dia Nacional do Surdo
27 de Setembro,Dia Mundial do Turismo
28 de Setembro,Dia Mundial Contra a Raiva
29 de Setembro,Dia Mundial do Coração
30 de Setembro,Dia da Secretária
01 de Outubro,Dia Internacional do Idoso e Dia do Vendedor
02 de Outubro,Dia Internacional da Não-Violência
03 de Outubro,Dia Mundial do Dentista
04 de Outubro,Dia Mundial dos Animais
05 de Outubro,Dia Mundial do Professor
06 de Outubro,Dia do Tecnólogo
07 de Outubro,Dia do Compositor
08 de Outubro,Dia do Nordestino
09 de Outubro,Dia Mundial dos Correios
10 de Outubro,Dia Mundial da Saúde Mental
11 de Outubro,Dia Nacional de Prevenção da Obesidade
12 de Outubro,Nossa Senhora Aparecida / Dia das Crianças
13 de Outubro,Dia do Fisioterapeuta e do Terapeuta Ocupacional
14 de Outubro,Dia Nacional da Pecuária
15 de Outubro,Dia do Professor
16 de Outubro,Dia Mundial da Alimentação
17 de Outubro,Dia Internacional para a Erradicação da Pobreza
18 de Outubro,Dia do Médico
19 de Outubro,Dia Nacional do Guarda-Chuva
20 de Outubro,Dia Internacional do Controlador de Tráfego Aéreo
21 de Outubro,Dia Nacional da Alimentação na Escola
22 de Outubro,Dia do Paraquedista
23 de Outubro,Dia do Aviador
24 de Outubro,Dia das Nações Unidas (ONU)
25 de Outubro,Dia do Sapateiro
26 de Outubro,Dia do Trabalhador da Construção Civil
27 de Outubro,Dia Nacional de Luta pelos Direitos da Pessoa com Deficiência
28 de Outubro,Dia do Funcionário Público
29 de Outubro,Dia Nacional do Livro
30 de Outubro,Dia do Comerciário
31 de Outubro,Dia das Bruxas (Halloween)
01 de Novembro,Dia de Todos os Santos
02 de Novembro,Finados
03 de Novembro,Dia da Instituição do Direito ao Voto da Mulher
04 de Novembro,Dia do Inventor
05 de Novembro,Dia Nacional da Cultura
06 de Novembro,Dia Nacional do Riso
07 de Novembro,Dia do Radialista
08 de Novembro,Dia do Ação de Graças (data móvel)
09 de Novembro,Dia do Hoteleiro
10 de Novembro,Dia Nacional de Prevenção e Combate à Surdez
11 de Novembro,Dia do Armistício
12 de Novembro,Dia Nacional do Supermercado
13 de Novembro,Dia Mundial da Gentileza
14 de Novembro,Dia Mundial do Diabetes
15 de Novembro,Proclamação da República
16 de Novembro,Dia Nacional dos Não-Fumantes
17 de Novembro,Dia Mundial da Prematuridade
18 de Novembro,Dia do Conselheiro Tutelar
19 de Novembro,Dia da Bandeira
20 de Novembro,Dia Nacional da Consciência Negra
21 de Novembro,Dia Mundial da Televisão
22 de Novembro,Dia do Músico
23 de Novembro,Dia Mundial de Ação de Graças (data móvel)
24 de Novembro,Dia do Quadro Auxiliar de Oficiais
25 de Novembro,Dia Internacional da Não Violência Contra a Mulher
26 de Novembro,Dia Nacional de Doar
27 de Novembro,Dia Nacional de Luta contra o Câncer de Mama
28 de Novembro,Dia Mundial de Ação de Graças (data móvel)
29 de Novembro,Dia Internacional de Solidariedade com o Povo Palestino
30 de Novembro,Dia do Estatuto da Terra
01 de Dezembro,Dia Mundial de Luta Contra a AIDS
02 de Dezembro,Dia Nacional do Samba
03 de Dezembro,Dia Internacional da Pessoa com Deficiência
04 de Dezembro,Dia do Perito Criminal
05 de Dezembro,Dia Internacional do Voluntário
06 de Dezembro,Dia Nacional de Mobilização dos Homens Pelo Fim da Violência Contra a Mulher
07 de Dezembro,Dia Nacional da Silvicultura
08 de Dezembro,Dia de Nossa Senhora da Conceição
09 de Dezembro,Dia Internacional Contra a Corrupção
10 de Dezembro,Dia Internacional dos Direitos Humanos
11 de Dezembro,Dia do Engenheiro
12 de Dezembro,Dia Mundial da Cobertura Universal de Saúde
13 de Dezembro,Dia do Marinheiro
14 de Dezembro,Dia Nacional do Ministério Público
15 de Dezembro,Dia do Arquiteto e Urbanista
16 de Dezembro,Dia do Reservista
17 de Dezembro,Dia do Engenheiro de Produção
18 de Dezembro,Dia Internacional dos Migrantes
19 de Dezembro,Dia do Atleta
20 de Dezembro,Dia do Mecânico
21 de Dezembro,Início do Verão
22 de Dezembro,Dia Nacional da Luta dos Povos Indígenas
23 de Dezembro,Dia do Vizinho
24 de Dezembro,Véspera de Natal
25 de Dezembro,Natal
26 de Dezembro,Dia da Lembrança
27 de Dezembro,Dia do Santo Estêvão
28 de Dezembro,Dia do Guarda-Vidas
29 de Dezembro,Dia de São Tomás Becket
30 de Dezembro,Dia do Salva-Vidas
31 de Dezembro,Véspera de Ano Novo
"""

def parse_dias_especiais(csv_text: str) -> Dict[str, str]:
    dias = {}
    lines = [l.strip() for l in csv_text.strip().splitlines() if l.strip()]
    # Skip header if present
    if lines and "Dia e Mês" in lines[0]:
        lines = lines[1:]
    for line in lines:
        # split only on first comma because some entries contain commas
        parts = line.split(",", 1)
        if len(parts) == 2:
            chave = parts[0].strip().lower()  # normalize to lowercase like '01 de janeiro'
            valor = parts[1].strip()
            dias[chave] = valor
    return dias

DIAS_ESPECIAIS_DICT = parse_dias_especiais(DIAS_ESPECIAIS_CSV)

# ----------------------- Funções de features temporais -----------------------
def is_dia_util(d: date) -> bool:
    return d.weekday() < 5 and d not in FERIADOS_BR

def get_nth_dia_util(d: date, n: int) -> Optional[date]:
    dia = d.replace(day=1)
    count = 0
    while dia.month == d.month:
        if is_dia_util(dia):
            count += 1
        if count == n:
            return dia
        dia += timedelta(days=1)
    return None

def get_ultimo_dia_util(d: date) -> date:
    if d.month == 12:
        ultimo = d.replace(year=d.year + 1, month=1, day=1) - timedelta(days=1)
    else:
        ultimo = d.replace(month=d.month + 1, day=1) - timedelta(days=1)
    while not is_dia_util(ultimo):
        ultimo -= timedelta(days=1)
    return ultimo

def calcular_features_data_full(d: date) -> Dict[str, Any]:
    week_number = d.isocalendar()[1]
    dia_do_mes = d.day
    quinto = get_nth_dia_util(d, 5)
    ultimo_util = get_ultimo_dia_util(d)

    # Black Friday / Cyber Monday
    primeiro_nov = date(d.year, 11, 1)
    diff = (4 - primeiro_nov.weekday() + 7) % 7
    primeira_sexta = primeiro_nov + timedelta(days=diff)
    black_friday = primeira_sexta + timedelta(days=21)
    cyber_monday = black_friday + timedelta(days=3)
    semana_black = (black_friday <= d <= cyber_monday)

    features = {
        "ParidadeDaSemana": "Par" if week_number % 2 == 0 else "Ímpar",
        "É5DiaDoMes": dia_do_mes == 5,
        "É10DiaDoMes": dia_do_mes == 10,
        "É20DiaDoMes": dia_do_mes == 20,
        "É5DiaUtil": d == quinto,
        "ÉUltimoDiaUtil": d == ultimo_util,
        "ÉBlackFriday": d == black_friday,
        "ÉCyberMonday": d == cyber_monday,
        "ÉSemanaBlackFriday": semana_black,
        "ÉPeriodo13Salario": d.month in (11, 12),
        "ÉFeriasEscolares": (d.month == 1 and week_number <= 3) or (d.month == 7) or (d.month == 12 and week_number >= 50)
    }
    return features
# --- utilitários lunares/sun sign simples (aproximações) ---
SYNODIC_MONTH = 29.53058867

def moon_age_in_days(d: date) -> float:
    """Calcula idade aproximada da lua em dias (0 = lua nova)."""
    # usa epoch conhecido de uma Lua nova: 2000-01-06 18:14 UTC
    epoch = date(2000, 1, 6)
    days = (d - epoch).days
    # fração baseado em mês sinódico
    age = (days % SYNODIC_MONTH)
    return float(age)

def moon_phase_name(age_days: float) -> str:
    """Retorna fase textual aproximada."""
    if age_days < 1.84566:
        return "Nova"
    elif age_days < 5.53699:
        return "Crescente inicial"
    elif age_days < 9.22831:
        return "Quarto Crescente"
    elif age_days < 12.91963:
        return "Crescente gibosa"
    elif age_days < 16.61096:
        return "Cheia"
    elif age_days < 20.30228:
        return "Minguante gibosa"
    elif age_days < 23.99361:
        return "Quarto Minguante"
    elif age_days < 27.68493:
        return "Minguante final"
    else:
        return "Nova"

def moon_distance_km(age_days: float) -> float:
    """Aproxima a distância da Lua (varia ~356400 a 406700 km)."""
    # aproximação simples como função cos
    import math
    # norma entre 0..2pi
    phi = (age_days / SYNODIC_MONTH) * 2 * math.pi
    # variação cíclica
    mean = 384400.0
    amp = 13000.0  # amplitude ~ +/- 13k
    return float(mean + amp * math.cos(phi))

def sun_sign_by_date(d: date) -> str:
    """Retorna signo solar baseado em tabela de cortes (datas inclusivas)."""
    # limites para signos (dia, mês) inclusive
    cuts = [
        ((20,1),"Aquário"),((19,2),"Peixes"),((20,3),"Áries"),((20,4),"Touro"),
        ((21,5),"Gêmeos"),((20,6),"Câncer"),((22,7),"Leão"),((22,8),"Virgem"),
        ((22,9),"Libra"),((22,10),"Escorpião"),((21,11),"Sagitário"),((21,12),"Capricórnio"),
    ]
    md = (d.day, d.month)
    for (day_cut, month_cut), sign in cuts:
        if (d.month == month_cut and d.day >= day_cut) or (d.month == (month_cut % 12) + 1 and d.day < day_cut):
            return sign
    # fallback
    return "Capricórnio"


# ----------------------- Classe A: ColetorMegaSena (com retry/backoff) -----------------------
class ColetorMegaSena:
    def __init__(self, base_path=BASE_PATH, sheet_name=SHEET_NAME, cache_path=CACHE_PATH, api_base=CAIXA_API_BASE,
                 backoff_sleep=0.4):
        self.base_path = base_path
        self.sheet_name = sheet_name
        self.cache_path = cache_path
        self.api_base = api_base
        self.backoff_sleep = backoff_sleep
        self.total_concursos = None
        self.cache_df = pd.DataFrame(columns=["Concurso", "Data Sorteio", "Valor_Arrecadado", "Valor_Acumulado"])
        self.cached_concursos = set()
        self.new_buffer = []
        self.progress_bar_len = 50  # <-- adicionar aqui

    def draw_bar(self, current, total, collected_total=None):
        """Desenha barra de progresso horizontal fixa"""
        progress = current / max(total, 1)
        filled = int(progress * self.progress_bar_len)
        bar = '█' * filled + '-' * (self.progress_bar_len - filled)
        pct = f"{progress * 100:6.2f}%"
        msg = f"{current:4d}/{total} {pct}"
        if collected_total is not None:
            msg += f" | 💾 {collected_total} no cache"
        print(f"\r[Coleta] |{bar}| {msg}", end='', flush=True)


    def _determine_total_from_base(self) -> int:
        """
        Lê a planilha 'dados_sena/saida_tratada.xlsx' e determina o último número de concurso e sua data.
        Retorna o total de concursos encontrados, sempre de forma dinâmica (sem valores fixos).
        """
        try:
            # caminho base
            base_path = os.path.join('dados_sena', 'saida_tratada.xlsx')

            if not os.path.exists(base_path):
                logging.error(f"Arquivo base '{base_path}' não encontrado.")
                return 0

            # lê todas as abas do Excel
            all_sheets = pd.read_excel(base_path, sheet_name=None, engine="openpyxl")

            # detecta a aba principal automaticamente
            main_sheet = find_main_sheet(all_sheets)
            df = all_sheets[main_sheet]

            # encontra as colunas relevantes
            col_concurso = next((c for c in df.columns if "concurso" in str(c).lower()), None)
            col_data = next((c for c in df.columns if "data" in str(c).lower()), None)

            if col_concurso is None:
                logging.error("Coluna 'Concurso' não encontrada no arquivo base.")
                return 0

            # obtém o último número de concurso
            df[col_concurso] = pd.to_numeric(df[col_concurso], errors="coerce")
            df = df.dropna(subset=[col_concurso])
            if df.empty:
                logging.warning("Arquivo base encontrado, mas sem valores válidos de 'Concurso'.")
                return 0

            last_concurso = int(df[col_concurso].max())

            # obtém também a data correspondente, se existir
            last_date = None
            if col_data and col_data in df.columns:
                try:
                    last_date = pd.to_datetime(
                        df.loc[df[col_concurso] == last_concurso, col_data].iloc[0],
                        errors="coerce"
                    )
                except Exception:
                    last_date = None

            # logs informativos
            if last_date is not None and pd.notna(last_date):
                logging.info(f"Último concurso na base: {last_concurso} ({last_date.date()}) — aba '{main_sheet}'")
                print(f"[INFO] Último na base: {last_concurso} ({last_date.date()})")
            else:
                logging.info(f"Último concurso na base: {last_concurso} — aba '{main_sheet}'")
                print(f"[INFO] Último na base: {last_concurso}")

            return last_concurso

        except Exception as e:
            logging.exception("Erro ao determinar total a partir da base 'saida_tratada.xlsx': %s", e)
            return 0




    def _load_cache(self):
        if os.path.exists(self.cache_path):
            try:
                df = pd.read_excel(self.cache_path, engine="openpyxl")
                expected = ["Concurso", "Data Sorteio", "Valor_Arrecadado", "Valor_Acumulado"]
                for c in expected:
                    if c not in df.columns:
                        df[c] = None
                self.cache_df = df
                self.cached_concursos = set(df["Concurso"].dropna().astype(int).tolist())
                logging.info("Cache carregado com %d concursos", len(self.cached_concursos))
            except Exception:
                logging.exception("Cache corrompido - recriando cache vazio.")
                self.cache_df = pd.DataFrame(columns=["Concurso", "Data Sorteio", "Valor_Arrecadado", "Valor_Acumulado"])
                self.cached_concursos = set()
        else:
            self.cache_df = pd.DataFrame(columns=["Concurso", "Data Sorteio", "Valor_Arrecadado", "Valor_Acumulado"])
            self.cached_concursos = set()

    def fetch_concurso(self, n: int) -> Optional[dict]:
        url = f"{self.api_base}/{n}"
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                resp = requests.get(url, headers={"accept": "application/json"}, timeout=12)
                if resp.status_code == 404:
                    return None
                resp.raise_for_status()
                j = resp.json()
                numero = j.get("numero") or j.get("concurso") or n
                data = j.get("dataApuracao") or j.get("dataProximoConcurso") or j.get("dataSorteio") or ""
                arrecadado = j.get("valorArrecadado") or j.get("valorArrecadadoConcurso") or None
                acumulado = j.get("valorAcumuladoProximoConcurso") or j.get("valorAcumulado") or None
                return {"Concurso": int(numero), "Data Sorteio": data, "Valor_Arrecadado": arrecadado, "Valor_Acumulado": acumulado}
            except requests.RequestException as re:
                wait = BACKOFF_BASE ** (attempt - 1)
                logging.warning("Request error concurso %d attempt %d: %s - waiting %.1fs", n, attempt, re, wait)
                time.sleep(wait)
            except Exception as e:
                logging.exception("Erro inesperado ao consultar concurso %d: %s", n, e)
                break
        # Se todas as tentativas falharem, loga e retorna None para continuar
        logging.error("Falha ao coletar concurso %d após %d tentativas", n, MAX_RETRIES)
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"Falha concurso {n}\\n")
        return None

    # def run_auto_backfill(self):
    #     """Executa coleta incremental de todos os concursos, com barra de progresso e cache incremental."""
    #     try:
    #         self.total_concursos = self._determine_total_from_base()
    #         self._load_cache()
    #         logging.info("Iniciando backfill 1..%d", self.total_concursos)

    #         for n in range(2, self.total_concursos + 1):
    #             # Atualiza barra simples no terminal (sem poluir a saída)
    #             self.draw_bar(len(self.cached_concursos), self.total_concursos, len(self.cached_concursos))

    #             # pula concursos já coletados
    #             if n in self.cached_concursos:
    #                 continue

    #             try:
    #                 data = self.fetch_concurso(n)
    #             except Exception as e:
    #                 logging.exception("Erro fetch_concurso %d: %s", n, e)
    #                 continue

    #             if not data:
    #                 # concurso indisponível, não adiciona linha vazia
    #                 continue

    #             # adiciona ao buffer e cache
    #             self.new_buffer.append(data)
    #             self.cached_concursos.add(n)

    #             # salva incrementalmente a cada 5 registros
    #             if len(self.new_buffer) >= 5:
    #                 tmp = pd.DataFrame(self.new_buffer)
    #                 self.cache_df = pd.concat([self.cache_df, tmp], ignore_index=True)
    #                 self.cache_df.drop_duplicates(subset=["Concurso"], inplace=True)
    #                 self.cache_df.sort_values(by="Concurso", inplace=True)
    #                 self.cache_df.to_excel(self.cache_path, index=False, engine="openpyxl")
    #                 self.new_buffer.clear()

    #             time.sleep(self.backfill_sleep)

    #         # salvamento final
    #         if self.new_buffer:
    #             tmp = pd.DataFrame(self.new_buffer)
    #             self.cache_df = pd.concat([self.cache_df, tmp], ignore_index=True)
    #             self.cache_df.drop_duplicates(subset=["Concurso"], inplace=True)
    #             self.cache_df.sort_values(by="Concurso", inplace=True)
    #             self.cache_df.to_excel(self.cache_path, index=False, engine="openpyxl")
    #             self.new_buffer.clear()

    #         # detectar faltantes e tentar nova varredura
    #         expected = set(range(1, self.total_concursos + 1))
    #         missing = sorted(list(expected - self.cached_concursos))
    #         if missing:
    #             logging.info("Concursos faltantes detectados: %d. Rodando segunda varredura.", len(missing))
    #             for n in missing:
    #                 try:
    #                     data = self.fetch_concurso(n)
    #                     if data:
    #                         self.cache_df = pd.concat([self.cache_df, pd.DataFrame([data])], ignore_index=True)
    #                         self.cache_df.drop_duplicates(subset=["Concurso"], inplace=True)
    #                 except Exception as e:
    #                     logging.warning("Falha ao recuperar concurso %d: %s", n, e)

    #             self.cache_df.sort_values(by="Concurso", inplace=True)
    #             self.cache_df.to_excel(self.cache_path, index=False, engine="openpyxl")


    #         # --- preencher Valor_Acumulado faltante com mediana/estimativa e marcar ---
    #         if "Valor_Acumulado" in self.cache_df.columns:
    #             # converte para numérico e retira zeros estranhos
    #             self.cache_df["Valor_Acumulado"] = pd.to_numeric(self.cache_df["Valor_Acumulado"], errors="coerce")
    #             med = int(self.cache_df["Valor_Acumulado"].dropna().median()) if self.cache_df["Valor_Acumulado"].dropna().size>0 else 3500000
    #             # define a coluna de flag
    #             if "Valor_Acumulado_Estimado" not in self.cache_df.columns:
    #                 self.cache_df["Valor_Acumulado_Estimado"] = False
    #             # preenche NaNs com mediana e marca
    #             mask_na = self.cache_df["Valor_Acumulado"].isna()
    #             if mask_na.any():
    #                 self.cache_df.loc[mask_na, "Valor_Acumulado"] = med
    #                 self.cache_df.loc[mask_na, "Valor_Acumulado_Estimado"] = True
    #             # salva novamente
    #             self.cache_df.to_excel(self.cache_path, index=False, engine="openpyxl")
    #             logging.info("Valor_Acumulado: preenchidos %d campos com estimativa %d", int(mask_na.sum()), med)


    #         # adiciona concurso futuro (próximo)
    #         next_num = self.total_concursos + 1
    #         print(f"\n🔍 Buscando dados do próximo concurso ({next_num})...")
    #         try:
    #             next_data = self.fetch_concurso(next_num)
    #             if next_data:
    #                 if int(next_data.get("Concurso", next_num)) not in self.cached_concursos:
    #                     self.cache_df = pd.concat(
    #                         [self.cache_df, pd.DataFrame([next_data])],
    #                         ignore_index=True
    #                     )
    #                     self.cache_df.to_excel(self.cache_path, index=False, engine="openpyxl")
    #                     print(f"✅ Próximo concurso {next_num} adicionado ao cache.")
    #             else:
    #                 print("⚠️ Próximo concurso ainda não disponível na API.")
    #         except Exception as e:
    #             print(f"⚠️ Erro ao buscar próximo concurso: {e}")

    #     except Exception as e:
    #         logging.exception("Erro geral no backfill: %s", e)

    def run_auto_backfill(self):
        """Executa coleta incremental de todos os concursos, com barra de progresso e cache incremental."""
        try:
            self.total_concursos = self._determine_total_from_base()
            self._load_cache()
            logging.info("Iniciando backfill 1..%d", self.total_concursos)

            for n in range(2, self.total_concursos + 1):
                # Atualiza barra simples no terminal (sem poluir a saída)
                self.draw_bar(len(self.cached_concursos), self.total_concursos, len(self.cached_concursos))

                # pula concursos já coletados
                if n in self.cached_concursos:
                    continue

                try:
                    data = self.fetch_concurso(n)
                except Exception as e:
                    logging.exception("Erro fetch_concurso %d: %s", n, e)
                    continue

                if not data:
                    continue  # concurso indisponível

                self.new_buffer.append(data)
                self.cached_concursos.add(n)

                # salva incrementalmente a cada 5 registros
                if len(self.new_buffer) >= 5:
                    tmp = pd.DataFrame(self.new_buffer)
                    self.cache_df = pd.concat([self.cache_df, tmp], ignore_index=True)
                    self.cache_df.drop_duplicates(subset=["Concurso"], inplace=True)
                    self.cache_df.sort_values(by="Concurso", inplace=True)
                    self.cache_df.to_excel(self.cache_path, index=False, engine="openpyxl")
                    self.new_buffer.clear()

                time.sleep(self.backoff_sleep)

            # salvamento final
            if self.new_buffer:
                tmp = pd.DataFrame(self.new_buffer)
                self.cache_df = pd.concat([self.cache_df, tmp], ignore_index=True)
                self.cache_df.drop_duplicates(subset=["Concurso"], inplace=True)
                self.cache_df.sort_values(by="Concurso", inplace=True)
                self.cache_df.to_excel(self.cache_path, index=False, engine="openpyxl")
                self.new_buffer.clear()

            # detectar faltantes e tentar nova varredura
            expected = set(range(1, self.total_concursos + 1))
            missing = sorted(list(expected - self.cached_concursos))
            if missing:
                logging.info("Concursos faltantes detectados: %d. Rodando segunda varredura.", len(missing))
                for n in missing:
                    try:
                        data = self.fetch_concurso(n)
                        if data:
                            self.cache_df = pd.concat([self.cache_df, pd.DataFrame([data])], ignore_index=True)
                            self.cache_df.drop_duplicates(subset=["Concurso"], inplace=True)
                    except Exception as e:
                        logging.warning("Falha ao recuperar concurso %d: %s", n, e)

                self.cache_df.sort_values(by="Concurso", inplace=True)
                self.cache_df.to_excel(self.cache_path, index=False, engine="openpyxl")

            # --- preencher Valor_Acumulado faltante com mediana/estimativa e marcar ---
            if "Valor_Acumulado" in self.cache_df.columns:
                self.cache_df["Valor_Acumulado"] = pd.to_numeric(self.cache_df["Valor_Acumulado"], errors="coerce")
                med = int(self.cache_df["Valor_Acumulado"].dropna().median()) if self.cache_df["Valor_Acumulado"].dropna().size > 0 else 3500000
                if "Valor_Acumulado_Estimado" not in self.cache_df.columns:
                    self.cache_df["Valor_Acumulado_Estimado"] = False
                mask_na = self.cache_df["Valor_Acumulado"].isna()
                if mask_na.any():
                    self.cache_df.loc[mask_na, "Valor_Acumulado"] = med
                    self.cache_df.loc[mask_na, "Valor_Acumulado_Estimado"] = True
                self.cache_df.to_excel(self.cache_path, index=False, engine="openpyxl")
                logging.info("Valor_Acumulado: preenchidos %d campos com estimativa %d", int(mask_na.sum()), med)

            # --- coleta real do próximo concurso (como test_coleta_proximo_concurso.py) ---
            next_num = self.total_concursos + 1
            print(f"\n[INFO] Último no arquivo: {self.total_concursos} → Consultando concurso {next_num}\n")

            url_api = f"https://servicebus2.caixa.gov.br/portaldeloterias/api/megasena/{next_num}"
            headers = {
                "accept": "application/json",
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
            }

            try:
                resp = requests.get(url_api, headers=headers, timeout=10)
                if resp.status_code == 200:
                    j = resp.json()
                    numero_retorno = j.get("numero")
                    if numero_retorno and int(numero_retorno) == next_num:
                        data_proximo = j.get("dataProximoConcurso") or j.get("dataApuracao", "")
                        valor_acumulado = (
                            j.get("valorAcumuladoProximoConcurso")
                            or j.get("valorEstimadoProximoConcurso")
                            or j.get("valorAcumulado")
                        )
                        valor_arrecadado = j.get("valorArrecadado", None)

                        next_data = {
                            "Concurso": next_num,
                            "Data Sorteio": data_proximo,
                            "Valor_Arrecadado": valor_arrecadado,
                            "Valor_Acumulado": valor_acumulado
                        }

                        self.cache_df = pd.concat([self.cache_df, pd.DataFrame([next_data])], ignore_index=True)
                        self.cache_df.drop_duplicates(subset=["Concurso"], inplace=True)
                        self.cache_df.sort_values(by="Concurso", inplace=True)
                        self.cache_df.to_excel(self.cache_path, index=False, engine="openpyxl")

                        print("======================================")
                        print(f"✅ Concurso consultado: {next_num}")
                        print(f" Data próximo: {data_proximo}")
                        print(f" Valor acumulado: {valor_acumulado}")
                        print(f" Valor estimado:  {j.get('valorEstimadoProximoConcurso', None)}")
                        print("======================================")
                    else:
                        print(f"⚠️ API retornou dados de outro concurso (numero={numero_retorno}). Ignorando para evitar deslocamento.")
                else:
                    print(f"⚠️ API da Caixa retornou status {resp.status_code} para o concurso {next_num}.")
            except Exception as e:
                print(f"⚠️ Erro ao buscar dados do próximo concurso {next_num}: {e}")
        except Exception as e:
            logging.exception("Erro geral no backfill: %s", e)

    def load_final_cache(self) -> pd.DataFrame:
        """Carrega o cache final (arquivo Excel) ou retorna cache atual em memória."""
        if os.path.exists(self.cache_path):
            return pd.read_excel(self.cache_path, engine="openpyxl")
        else:
            return self.cache_df.copy()

# ----------------------- Classe B: EnriquecedorData -----------------------
class EnriquecedorData:
    def __init__(self, df: pd.DataFrame):
        self.df = df.copy()
        self.dias_map = DIAS_ESPECIAIS_DICT  # chave: '01 de janeiro' (lowercase) -> valor

    def _normalize_key(self, d: date) -> str:
        """Transforma 01 de Janeiro -> '01 de janeiro' com meses em português"""
        meses = {
            1: "janeiro", 2: "fevereiro", 3: "março", 4: "abril",
            5: "maio", 6: "junho", 7: "julho", 8: "agosto",
            9: "setembro", 10: "outubro", 11: "novembro", 12: "dezembro"
        }
        return f"{d.day:02d} de {meses[d.month]}"

    def enrich_row(self, row: pd.Series) -> Dict[str, Any]:
        # aceita formatos: 'YYYY-MM-DD' (ISO) ou datetime/date
        raw = row.get("Data Sorteio") or row.get("DataSorteio") or row.get("Data") or ""
        if not raw or pd.isna(raw):
            return {}
        # normaliza para date
        d = None
        if isinstance(raw, str):
            s = raw.split("T")[0]
            for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d"):
                try:
                    d = datetime.strptime(s, fmt).date()
                    break
                except Exception:
                    continue
            if d is None:
                # tenta parse flexível
                try:
                    d = pd.to_datetime(s).date()
                except Exception:
                    return {}
        elif isinstance(raw, (datetime, date, pd.Timestamp)):
            d = pd.to_datetime(raw).date()
        else:
            return {}
        # feats = calcular_features_data_full(d)
        # key = self._normalize_key(d)
        feats = calcular_features_data_full(d)
        key = self._normalize_key(d)
        feats["DiaEspecialAno"] = self.dias_map.get(key, "")
        # --- lunar & solar extras:
        age = moon_age_in_days(d)
        feats["IdadeDaLua"] = round(age, 3)
        feats["FaseDaLua"] = moon_phase_name(age)
        feats["DistanciaLua_km"] = round(moon_distance_km(age), 1)
        feats["SignoSolar"] = sun_sign_by_date(d)
        feats["FinalDeSemana"] = (d.weekday() >= 5)


        feats["DiaEspecialAno"] = self.dias_map.get(key, "")
        # outros campos de enriquecimento já na função calcular_features_data_full
        return feats

    def run_enrichment(self, save_inplace: bool = True) -> pd.DataFrame:
        if self.df.empty:
            logging.warning("DataFrame vazio para enriquecimento.")
            return self.df
        enriched = []
        for idx, row in self.df.iterrows():
            try:
                feats = self.enrich_row(row)
                enriched.append(feats)
                for k, v in feats.items():
                    self.df.at[idx, k] = v
            except Exception as e:
                logging.exception("Falha ao enriquecer idx=%s: %s", idx, e)
        if save_inplace:
            # salva para não perder trabalho
            try:
                self.df.to_excel(EXCEL_FINAL.replace(".xlsx", "_cache_enriquecido.xlsx"), index=False, engine="openpyxl")
            except Exception:
                pass
        return self.df

# ----------------------- Classe C: ExportadorData -----------------------
class ExportadorData:
    def __init__(self, df: pd.DataFrame, arquivo_saida: str = EXCEL_FINAL):
        self.df = df.copy()
        self.arquivo_saida = arquivo_saida

    def preparar_para_ml(self, df: pd.DataFrame) -> pd.DataFrame:
        """Cria versão numérica das colunas da planilha Visual."""
        df_ml = df.copy()

        # --- Conversão de datas em colunas separadas ---
        def safe_parts(x):
            if pd.isna(x) or x is None or str(x).strip() == "":
                return (None, None, None, None)
            s = str(x).split("T")[0]
            for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d"):
                try:
                    dt = datetime.strptime(s, fmt)
                    break
                except Exception:
                    continue
            else:
                try:
                    dt = pd.to_datetime(s)
                except Exception:
                    return (None, None, None, None)
            return (dt.weekday() + 1, dt.day, dt.month, dt.year)

        parts = df_ml.apply(lambda r: safe_parts(r.get("Data Sorteio") or r.get("DataSorteio") or r.get("Data")), axis=1)
        df_ml["DiaSemanaNum"] = [p[0] for p in parts]
        df_ml["Dia"] = [p[1] for p in parts]
        df_ml["Mes"] = [p[2] for p in parts]
        df_ml["Ano"] = [p[3] for p in parts]

        # --- Mapas de conversão ---
        mapa_binario = {"Sim": 1, "Não": 0, True: 1, False: 0, "True": 1, "False": 0}
        mapa_paridade = {"Par": 0, "Ímpar": 1}
        mapa_texto_diaespecial = {v: i + 1 for i, v in enumerate(DIAS_ESPECIAIS_DICT.values())}

        # --- Conversão geral de texto para numérico ---
        for col in df_ml.columns:
            if df_ml[col].dtype == object:
                df_ml[col] = df_ml[col].map(mapa_binario).fillna(df_ml[col])
                df_ml[col] = df_ml[col].map(mapa_paridade).fillna(df_ml[col])
                if col == "DiaEspecialAno":
                    df_ml[col] = df_ml[col].map(mapa_texto_diaespecial).fillna(0)

        # --- Novas features: Lua e SignoSolar ---
        mapa_fase_lua = {
            "Nova": 1,
            "Crescente inicial": 2,
            "Quarto Crescente": 3,
            "Crescente gibosa": 4,
            "Cheia": 5,
            "Minguante gibosa": 6,
            "Quarto Minguante": 7,
            "Minguante final": 8
        }

        mapa_signo = {
            "Áries": 1, "Touro": 2, "Gêmeos": 3, "Câncer": 4,
            "Leão": 5, "Virgem": 6, "Libra": 7, "Escorpião": 8,
            "Sagitário": 9, "Capricórnio": 10, "Aquário": 11, "Peixes": 12
        }

        if "FaseDaLua" in df_ml.columns:
            df_ml["FaseDaLua"] = df_ml["FaseDaLua"].map(mapa_fase_lua).fillna(0).astype(int)

        if "SignoSolar" in df_ml.columns:
            df_ml["SignoSolar"] = df_ml["SignoSolar"].map(mapa_signo).fillna(0).astype(int)

        if "FinalDeSemana" in df_ml.columns:
            df_ml["FinalDeSemana"] = df_ml["FinalDeSemana"].map(mapa_binario).fillna(0).astype(int)

        # --- Conversão final: tudo que for numérico tenta converter ---
        for col in df_ml.columns:
            try:
                df_ml[col] = pd.to_numeric(df_ml[col], errors="ignore")
            except Exception:
                pass

        return df_ml


    def ajustar_largura_colunas(self, writer):
        # Ajuste automático baseado no conteúdo real das células
        workbook = writer.book
        for sheet_name in writer.sheets:
            worksheet = writer.sheets[sheet_name]
            for col_idx, col in enumerate(worksheet.columns, start=1):
                max_length = 0
                col_letter = get_column_letter(col_idx)
                for cell in col:
                    try:
                        if cell.value is None:
                            continue
                        v = str(cell.value)
                        # calcula tamanho considerando caracteres multibyte
                        length = len(v)
                        if length > max_length:
                            max_length = length
                    except Exception:
                        continue
                adjusted = max_length + 2
                worksheet.column_dimensions[col_letter].width = adjusted

    # def salvar(self):
    #     if self.df.empty:
    #         logging.warning("DataFrame vazio no exportador. Nada a exportar.")
    #         return
    #     #df_visual = self.df.copy()

    #     # garante colunas de data também no visual (para manter layout idêntico)
    #     def safe_parts_visual(x):
    #         if pd.isna(x) or x is None or str(x).strip() == "":
    #             return (None, None, None, None)
    #         s = str(x).split("T")[0]
    #         for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d"):
    #             try:
    #                 dt = datetime.strptime(s, fmt)
    #                 break
    #             except Exception:
    #                 continue
    #         else:
    #             try:
    #                 dt = pd.to_datetime(s)
    #             except Exception:
    #                 return (None, None, None, None)
    #         return (dt.weekday()+1, dt.day, dt.month, dt.year)

    #     parts_visual = df_visual.apply(lambda r: safe_parts_visual(r.get("Data Sorteio") or r.get("DataSorteio") or r.get("Data")), axis=1)
    #     df_visual["DiaSemanaNum"] = [p[0] for p in parts_visual]
    #     df_visual["Dia"] = [p[1] for p in parts_visual]
    #     df_visual["Mes"] = [p[2] for p in parts_visual]
    #     df_visual["Ano"] = [p[3] for p in parts_visual]

    #     df_ml = self.preparar_para_ml(self.df.copy())
    #     try:
    #         with pd.ExcelWriter(self.arquivo_saida, engine="openpyxl") as writer:
    #             df_visual.to_excel(writer, sheet_name="Visual", index=False)
    #             df_ml.to_excel(writer, sheet_name="ML", index=False)
    #             #self.adicionar_aba_365_dias(writer)
    #             # Agora ajusta larguras com base no conteúdo completo de cada planilha
    #             self.ajustar_largura_colunas(writer)
    #         logging.info("Excel salvo em %s", self.arquivo_saida)
    #     except Exception as e:
    #         logging.exception("Erro ao salvar Excel final: %s", e)
    #     # salva resumo
    #     try:
    #         with open(RESUMO_TXT, "w", encoding="utf-8") as f:
    #             f.write("Resumo dos dados coletados e enriquecidos\\n")
    #             f.write(f"Gerado em: {datetime.now().isoformat()}\\n\\n")
    #             f.write(f"Total linhas: {len(self.df)}\\n")
    #             f.write(f"Total colunas: {len(self.df.columns)}\\n")
    #             # identifica ausentes em colunas essenciais
    #             missing_data = {c: int(self.df[c].isna().sum()) for c in ["Data Sorteio", "Valor_Acumulado"] if c in self.df.columns}
    #             f.write("Ausentes por coluna essencial:\\n")
    #             for k, v in missing_data.items():
    #                 f.write(f" - {k}: {v}\\n")
    #         logging.info("Resumo TXT salvo em %s", RESUMO_TXT)
    #     except Exception as e:
    #         logging.exception("Falha ao salvar resumo TXT: %s", e)
    def salvar(self):
        if self.df.empty:
            logging.warning("DataFrame vazio no exportador. Nada a exportar.")
            return

        # Garantir df_visual (cópia para a aba Visual - mantemos o layout original)
        df_visual = self.df.copy()

        # garante colunas de data também no visual (para manter layout idêntico)
        def safe_parts_visual(x):
            if pd.isna(x) or x is None or str(x).strip() == "":
                return (None, None, None, None)
            s = str(x).split("T")[0]
            for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d"):
                try:
                    dt = datetime.strptime(s, fmt)
                    break
                except Exception:
                    continue
            else:
                try:
                    dt = pd.to_datetime(s)
                except Exception:
                    return (None, None, None, None)
            return (dt.weekday() + 1, dt.day, dt.month, dt.year)

        parts_visual = df_visual.apply(lambda r: safe_parts_visual(r.get("Data Sorteio") or r.get("DataSorteio") or r.get("Data")), axis=1)
        df_visual["DiaSemanaNum"] = [p[0] for p in parts_visual]
        df_visual["Dia"] = [p[1] for p in parts_visual]
        df_visual["Mes"] = [p[2] for p in parts_visual]
        df_visual["Ano"] = [p[3] for p in parts_visual]

        df_ml = self.preparar_para_ml(self.df.copy())
        try:
            with pd.ExcelWriter(self.arquivo_saida, engine="openpyxl") as writer:
                df_visual.to_excel(writer, sheet_name="Visual", index=False)
                df_ml.to_excel(writer, sheet_name="ML", index=False)
                #self.adicionar_aba_365_dias(writer)
                # Agora ajusta larguras com base no conteúdo completo de cada planilha
                self.ajustar_largura_colunas(writer)
            logging.info("Excel salvo em %s", self.arquivo_saida)
        except Exception as e:
            logging.exception("Erro ao salvar Excel final: %s", e)

        # salva resumo
        try:
            with open(RESUMO_TXT, "w", encoding="utf-8") as f:
                f.write("Resumo dos dados coletados e enriquecidos\n")
                f.write(f"Gerado em: {datetime.now().isoformat()}\n\n")
                f.write(f"Total linhas: {len(self.df)}\n")
                f.write(f"Total colunas: {len(self.df.columns)}\n")
                # identifica ausentes em colunas essenciais
                missing_data = {c: int(self.df[c].isna().sum()) for c in ["Data Sorteio", "Valor_Acumulado"] if c in self.df.columns}
                f.write("Ausentes por coluna essencial:\n")
                for k, v in missing_data.items():
                    f.write(f" - {k}: {v}\n")
            logging.info("Resumo TXT salvo em %s", RESUMO_TXT)
        except Exception as e:
            logging.exception("Falha ao salvar resumo TXT: %s", e)




# ----------------------- Orquestração principal -----------------------
def main():
    try:
        print("[INFO] Iniciando pipeline ColetorMegaSena_v2_FINAL...")
        coletor = ColetorMegaSena()
        coletor.run_auto_backfill()
        df_cache = coletor.load_final_cache()
        if df_cache.empty:
            print("[WARN] Cache vazio. Encerrando.")
            return
        # Enriquecimento
        enr = EnriquecedorData(df_cache)
        df_enriched = enr.run_enrichment(save_inplace=True)
        # Export
        exporter = ExportadorData(df_enriched)
        exporter.salvar()
        print("[OK] Pipeline finalizado. Arquivos gerados em:", OUTPUT_DIR)
    except Exception as e:
        logging.exception("Erro fatal no main: %s", e)
        print("Erro fatal. Veja logs.")

if __name__ == '__main__':
    main()
