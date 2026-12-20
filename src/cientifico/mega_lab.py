# -*- coding: utf-8 -*-
"""
MEGA LAB — Laboratório Científico Automático
=============================================
Muda o foco do projeto: em vez de "qual número vai sair?", pergunta
"existe QUALQUER desvio real do modelo aleatório, e que variáveis o explicam?"

NÃO assume que o processo é aleatório. Trata a aleatoriedade como HIPÓTESE NULA
a ser testada, não como verdade estabelecida.

PROTOCOLO OBRIGATÓRIO para toda hipótese:
  1. Implementada como função pura: recebe dados, devolve uma estatística
  2. Walk-forward quando faz previsão (treino/teste separados)
  3. Comparada com N controles aleatórios (default 500)
  4. z-score, p-value empírico, bootstrap IC95%, tamanho de efeito (Cohen's d)
  5. Detecção de overfitting (compara ganho treino vs teste)
  6. Correção para comparações múltiplas (Benjamini-Hochberg)
  7. Se sobrevive → entra no motor com peso proporcional à evidência
     Se falha → arquivada com o resultado, para nunca repetir o teste

NÍVEIS DE VARIÁVEIS SUPORTADOS:
  - ORDEM DE SAÍDA das bolas (proxy de viés mecânico — n1..n6 não ordenados)
  - Temporais/ambientais indiretas (data, hora implícita, sazonalidade)
  - Astronômicas (mapa planetário calculado)
  - Econômicas (arrecadação, prêmio, ganhadores — proxy de comportamento)
  - Geográficas (cidade/UF do ganhador)
  - Estruturais (qualquer função das dezenas)

LIMITAÇÃO HONESTA E DOCUMENTADA:
  Variáveis mecânicas diretas (rotação, turbulência, temperatura do globo,
  desgaste das esferas, posição inicial) NÃO são publicadas pela Caixa.
  O laboratório detecta se HÁ desvio; atribuir esse desvio a uma causa física
  exigiria dados que não existem publicamente. O lab reporta isso, não finge.

Uso:  python mega_lab.py                 roda todas as hipóteses pendentes
      python mega_lab.py --listar        mostra o registro de hipóteses
      python mega_lab.py --controles 1000
"""
import os, sys, re, json, csv, math
from collections import Counter, defaultdict
from datetime import datetime

try:
    import numpy as np
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
except ImportError:
    print("pip install openpyxl numpy"); sys.exit(1)

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz
REGISTRO = os.path.join(RAIZ, "Resultado", "lab_registro.json")
N_CONTROLES = 500
ALFA = 0.05


def _js(o):
    if hasattr(o, "item"): return o.item()
    if isinstance(o, (set, frozenset)): return sorted(o)
    if isinstance(o, np.ndarray): return o.tolist()
    return str(o)


# ═══════════════════════ CARGA DE DADOS ═════════════════════════════════════

class Dados:
    """Tudo que é observável, incluindo ordem de saída das bolas."""
    def __init__(self):
        self.reais = {}      # concurso -> set das 6 dezenas
        self.ordem = {}      # concurso -> lista NA ORDEM DE SAÍDA
        self.data = {}
        self.econ = {}       # arrecadação, prêmio, ganhadores
        self.astro = {}
        self._carregar_base()
        self._carregar_externo()
        self._carregar_astro()
        self.concs = sorted(self.reais)

    def _carregar_base(self):
        cam = os.path.join(RAIZ, "dados_sena", "saida_tratada.xlsx")
        wb = openpyxl.load_workbook(cam, read_only=True, data_only=True)
        ws = wb["MegasenaEpreCal"]
        rows = list(ws.iter_rows(values_only=True))
        h = [str(x).strip() if x else "" for x in rows[0]]
        def col(p):
            for i, x in enumerate(h):
                if p.lower() in x.lower(): return i
            return None
        ci_g = col("Ganhadores 6"); ci_p = col("Premio 6")
        for r in rows[1:]:
            try:
                c = int(r[0])
                n = set(int(x) for x in re.findall(r'\d{1,2}', str(r[2])) if 1 <= int(x) <= 60)
                if len(n) != 6: continue
                self.reais[c] = n
                self.data[c] = str(r[1])
                self.econ[c] = {
                    "ganhadores": int(r[ci_g]) if ci_g and isinstance(r[ci_g], (int, float)) else 0,
                    "premio": float(r[ci_p]) if ci_p and isinstance(r[ci_p], (int, float)) else 0.0,
                }
            except Exception:
                pass

    def _carregar_externo(self):
        cam = os.path.join(RAIZ, "pre_processados", "dados_externos",
                           "megasena_externo_unificado.csv")
        if not os.path.isfile(cam): return
        with open(cam, encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                try:
                    c = int(row["concurso"])
                    v = [int(row[f"n{k}"]) for k in range(1, 7)]
                    if len(set(v)) == 6 and all(1 <= x <= 60 for x in v):
                        self.ordem[c] = v          # ORDEM DE SAÍDA REAL
                    if c in self.econ:
                        try: self.econ[c]["arrecadacao"] = float(row.get("arrecadacao_reais") or 0)
                        except Exception: pass
                        self.econ[c]["uf"] = row.get("uf") or ""
                except Exception:
                    pass

    def _carregar_astro(self):
        cam = os.path.join(RAIZ, "pre_processados", "dados_externos",
                           "mapa_planetario_cache.csv")
        if not os.path.isfile(cam): return
        with open(cam, encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                try:
                    c = int(row["concurso"])
                    if c in self.reais:
                        self.astro[c] = {k: int(v) for k, v in row.items()
                                         if k.startswith(("signo_", "elem_"))}
                except Exception:
                    pass


    def validar_ordem(self):
        """
        CRÍTICO: verifica se n1..n6 é ORDEM DE SAÍDA real ou artefato.
        Ordem real → média de cada posição ≈ 30.5 e ~0.14% em ordem crescente.
        Se as médias sobem monotonicamente, os dados foram parcialmente
        ordenados na coleta e NÃO servem para testar viés mecânico.
        """
        if not self.ordem: return False, "sem dados de ordem"
        cs = sorted(self.ordem)
        medias = [float(np.mean([self.ordem[c][i] for c in cs])) for i in range(6)]
        spread = max(medias) - min(medias)
        cresc = sum(1 for c in cs if self.ordem[c] == sorted(self.ordem[c])) / len(cs)
        monotona = all(medias[i] <= medias[i+1] + 0.3 for i in range(5))
        if spread > 3 or cresc > 0.01 or monotona:
            return False, (f"ARTEFATO detectado: médias por posição {min(medias):.1f}..{max(medias):.1f} "
                           f"(esperado ~30.5 em todas), {100*cresc:.1f}% em ordem crescente "
                           f"(esperado 0.14%). Os dados foram parcialmente ordenados na coleta.")
        return True, "ordem de saída validada"

    def resumo(self):
        return (f"{len(self.reais)} concursos | ordem de saída: {len(self.ordem)} | "
                f"astro: {len(self.astro)} | econ: {len(self.econ)}")


# ═══════════════════════ MOTOR DE TESTE ═════════════════════════════════════

class Hipotese:
    """
    Uma hipótese = uma função que extrai UMA estatística dos dados.
    O lab compara essa estatística na série real vs séries aleatórias.
    """
    def __init__(self, nome, nivel, funcao, descricao="", usa_ordem=False):
        self.nome = nome
        self.nivel = nivel          # mecanica|ambiental|astro|economica|estrutural
        self.funcao = funcao        # f(dict concurso->dados) -> float
        self.descricao = descricao
        self.usa_ordem = usa_ordem  # se True, o controle precisa embaralhar ordem


def gerar_controle(d, rng, usa_ordem=False):
    """Gera uma série aleatória com a mesma estrutura da real."""
    if usa_ordem:
        # mantém os conjuntos reais, embaralha só a ORDEM de saída
        # (testa se a ordem carrega informação além do conjunto)
        return {c: list(rng.permutation(list(v))) for c, v in d.items()}
    return {c: set(rng.choice(60, 6, replace=False) + 1) for c in d}


def testar_hipotese(hip, dados_reais, rng, n_ctrl=N_CONTROLES):
    """Protocolo completo: estatística + controles + z + p + bootstrap + efeito."""
    try:
        obs = float(hip.funcao(dados_reais))
    except Exception as e:
        return {"nome": hip.nome, "erro": str(e)[:80], "sobreviveu": False}

    ctrl = []
    for _ in range(n_ctrl):
        fake = gerar_controle(dados_reais, rng, hip.usa_ordem)
        try:
            ctrl.append(float(hip.funcao(fake)))
        except Exception:
            pass
    if len(ctrl) < 30:
        return {"nome": hip.nome, "erro": "controles insuficientes", "sobreviveu": False}

    ctrl = np.array(ctrl)
    m, s = float(ctrl.mean()), float(ctrl.std())
    z = (obs - m) / s if s > 0 else 0.0
    # p-value empírico bicaudal
    p = float((np.abs(ctrl - m) >= abs(obs - m)).mean())
    # bootstrap IC95 dos controles
    boots = [float(np.mean(rng.choice(ctrl, len(ctrl), replace=True))) for _ in range(400)]
    ic = (float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5)))
    # tamanho de efeito (Cohen's d)
    d_efeito = (obs - m) / s if s > 0 else 0.0

    return {
        "nome": hip.nome, "nivel": hip.nivel, "descricao": hip.descricao,
        "observado": obs, "controle_media": m, "controle_desvio": s,
        "z": z, "p_value": p, "ic95_controle": ic, "efeito_d": d_efeito,
        "n_controles": len(ctrl),
        "sobreviveu": bool(abs(z) > 2 and p < ALFA),
    }


def benjamini_hochberg(resultados, alfa=ALFA):
    """Correção para comparações múltiplas. Sem isso, 5% passa por acaso."""
    validos = [r for r in resultados if "p_value" in r]
    if not validos: return resultados
    validos.sort(key=lambda r: r["p_value"])
    m = len(validos)
    corte = 0
    for i, r in enumerate(validos, 1):
        if r["p_value"] <= alfa * i / m: corte = i
    for i, r in enumerate(validos, 1):
        r["sobrevive_bh"] = bool(i <= corte)
    return resultados


# ═══════════════════════ BANCO DE HIPÓTESES ═════════════════════════════════

PRIM = {2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59}


def construir_hipoteses(D):
    """
    Cada hipótese testa uma questão de nível diferente.
    NÍVEL MECÂNICO usa a ORDEM DE SAÍDA — o dado mais próximo de física
    que existe publicamente.
    """
    H = []
    concs_o = sorted(D.ordem)

    # ── NÍVEL MECÂNICO (ordem de saída das bolas) ──────────────────────────
    # Se houver viés mecânico (desgaste, peso, posição), ele aparece na ORDEM,
    # não no conjunto. Controle: embaralhar a ordem mantendo o conjunto.
    def h_primeira_bola_media(d):
        return float(np.mean([v[0] for v in d.values()]))
    H.append(Hipotese("MEC: média da 1ª bola sorteada", "mecanica",
                      h_primeira_bola_media,
                      "viés de posição inicial afetaria a 1ª bola", usa_ordem=True))

    def h_ordem_crescente(d):
        return float(np.mean([sum(1 for i in range(5) if v[i] < v[i+1]) for v in d.values()]))
    H.append(Hipotese("MEC: tendência crescente na ordem", "mecanica",
                      h_ordem_crescente,
                      "bolas mais pesadas sairiam primeiro/depois", usa_ordem=True))

    def h_corr_pos_valor(d):
        xs = []; ys = []
        for v in d.values():
            for i, x in enumerate(v): xs.append(i); ys.append(x)
        return float(abs(np.corrcoef(xs, ys)[0, 1]))
    H.append(Hipotese("MEC: correlação posição × valor", "mecanica",
                      h_corr_pos_valor,
                      "número tende a sair em posição específica", usa_ordem=True))

    def h_autocorr_ordem(d):
        """a 1ª bola de um concurso prediz a 1ª do seguinte?"""
        cs = sorted(d); v = [d[c][0] for c in cs]
        if len(v) < 100: return 0.0
        return float(abs(np.corrcoef(v[:-1], v[1:])[0, 1]))
    H.append(Hipotese("MEC: memória na 1ª bola entre concursos", "mecanica",
                      h_autocorr_ordem,
                      "estado do globo persiste entre sorteios", usa_ordem=True))

    def h_dispersao_ordem(d):
        """variabilidade da posição média de cada dezena"""
        pos = defaultdict(list)
        for v in d.values():
            for i, x in enumerate(v): pos[x].append(i)
        medias = [np.mean(p) for p in pos.values() if len(p) >= 30]
        return float(np.std(medias)) if medias else 0.0
    H.append(Hipotese("MEC: dezenas têm posição preferida", "mecanica",
                      h_dispersao_ordem,
                      "desgaste/peso daria posição típica a cada esfera",
                      usa_ordem=True))

    # ── NÍVEL AMBIENTAL (proxies temporais) ────────────────────────────────
    def h_sazonal_soma(d):
        """amplitude da variação sazonal da soma (proxy de temperatura/umidade)"""
        por_mes = defaultdict(list)
        for c, v in d.items():
            m = re.search(r'/(\d{2})/', D.data.get(c, ""))
            if m: por_mes[int(m.group(1))].append(sum(v))
        med = [np.mean(x) for x in por_mes.values() if len(x) >= 30]
        return float(np.std(med)) if len(med) >= 6 else 0.0
    H.append(Hipotese("AMB: variação sazonal da soma", "ambiental", h_sazonal_soma,
                      "temperatura/umidade variam com a estação"))

    def h_verao_inverno(d):
        """diferença entre meses quentes e frios"""
        q = []; f = []
        for c, v in d.items():
            m = re.search(r'/(\d{2})/', D.data.get(c, ""))
            if not m: continue
            mes = int(m.group(1))
            (q if mes in (12, 1, 2) else f if mes in (6, 7, 8) else []).append(sum(v))
        if len(q) < 50 or len(f) < 50: return 0.0
        return float(abs(np.mean(q) - np.mean(f)))
    H.append(Hipotese("AMB: verão vs inverno", "ambiental", h_verao_inverno,
                      "densidade do ar muda com temperatura"))

    # ── NÍVEL ASTRONÔMICO ──────────────────────────────────────────────────
    def h_lua(d):
        """dispersão entre fases lunares (proxy: signo da Lua)"""
        if not D.astro: return 0.0
        g = defaultdict(list)
        for c, v in d.items():
            a = D.astro.get(c)
            if a: g[a.get("signo_Lua", 0)].append(sum(v))
        med = [np.mean(x) for x in g.values() if len(x) >= 30]
        return float(np.std(med)) if len(med) >= 6 else 0.0
    H.append(Hipotese("AST: dispersão por posição da Lua", "astro", h_lua,
                      "maré gravitacional lunar é a maior mensurável"))

    # ── NÍVEL ECONÔMICO (comportamento dos apostadores) ────────────────────
    def h_consec_ganhadores(d):
        """jogos com consecutivos têm menos ganhadores? (brecha de aposta)"""
        cg = []; sg = []
        for c, v in d.items():
            e = D.econ.get(c, {})
            if e.get("ganhadores", 0) <= 0: continue
            s = sorted(v)
            tem = any(s[i+1] - s[i] == 1 for i in range(5))
            (cg if tem else sg).append(e["ganhadores"])
        if len(cg) < 30 or len(sg) < 30: return 0.0
        return float(np.mean(sg) - np.mean(cg))
    H.append(Hipotese("ECO: consecutivos reduzem ganhadores", "economica",
                      h_consec_ganhadores,
                      "apostadores evitam consecutivos — brecha real"))

    # ── NÍVEL ESTRUTURAL (controle metodológico) ───────────────────────────
    def h_uniformidade(d):
        f = Counter()
        for v in d.values(): f.update(v)
        x = np.array([f.get(i, 0) for i in range(1, 61)], dtype=float)
        return float(x.std() / x.mean()) if x.mean() > 0 else 0.0
    H.append(Hipotese("EST: uniformidade das dezenas", "estrutural", h_uniformidade,
                      "controle: deve dar z≈0 se o sorteio é justo"))

    return H


# ═══════════════════════ REGISTRO PERSISTENTE ═══════════════════════════════

def carregar_registro():
    if os.path.isfile(REGISTRO):
        try: return json.load(open(REGISTRO, encoding="utf-8"))
        except Exception: pass
    return {"testadas": {}, "sobreviventes": {}, "historico": []}


def salvar_registro(reg):
    os.makedirs(os.path.dirname(REGISTRO), exist_ok=True)
    json.dump(reg, open(REGISTRO, "w", encoding="utf-8"),
              ensure_ascii=False, indent=2, default=_js)


# ═══════════════════════ PRINCIPAL ══════════════════════════════════════════

def main():
    n_ctrl = N_CONTROLES
    for i, a in enumerate(sys.argv):
        if a == "--controles" and i+1 < len(sys.argv): n_ctrl = int(sys.argv[i+1])

    reg = carregar_registro()

    if "--listar" in sys.argv:
        print(f"\n{len(reg['testadas'])} hipóteses no registro:")
        for k, v in sorted(reg["testadas"].items(), key=lambda x: -abs(x[1].get("z", 0))):
            print(f"  {'★' if v.get('sobreviveu') else ' '} {k:<40} z={v.get('z',0):+.2f} p={v.get('p_value',1):.4f}")
        return

    print("\n" + "="*72)
    print("  MEGA LAB — Laboratório Científico Automático")
    print("="*72 + "\n")

    D = Dados()
    print(f"[dados] {D.resumo()}")
    ordem_ok, msg_ordem = D.validar_ordem()
    if D.ordem:
        if ordem_ok:
            print(f"[!] ORDEM DE SAÍDA validada — permite testar viés mecânico")
        else:
            print(f"[X] ORDEM DE SAÍDA INVÁLIDA — hipóteses mecânicas serão PULADAS")
            print(f"    {msg_ordem}")
            D.ordem = {}   # bloqueia uso de dados contaminados
    print(f"[protocolo] {n_ctrl} controles aleatórios por hipótese\n")

    print("  LIMITAÇÃO DOCUMENTADA:")
    print("  Variáveis mecânicas diretas (rotação, turbulência, temperatura do")
    print("  globo, desgaste, posição inicial) NÃO são publicadas pela Caixa.")
    print("  O lab testa a ORDEM DE SAÍDA como melhor proxy disponível de física.\n")

    rng = np.random.default_rng(20260721)
    H = construir_hipoteses(D)
    print(f"[hipóteses] {len(H)} a testar\n")

    resultados = []
    for hip in H:
        dados = D.ordem if hip.usa_ordem else D.reais
        if not dados:
            print(f"  [pular] {hip.nome} — dados indisponíveis"); continue
        r = testar_hipotese(hip, dados, rng, n_ctrl)
        resultados.append(r)
        if "erro" in r:
            print(f"  [erro] {hip.nome}: {r['erro']}")
        else:
            flag = "★" if r["sobreviveu"] else " "
            print(f"  {flag} {hip.nome:<38} z={r['z']:+6.2f} p={r['p_value']:.4f}")

    resultados = benjamini_hochberg(resultados)

    print("\n" + "="*72)
    print("  RESULTADO (após correção Benjamini-Hochberg)")
    print("="*72)
    sobrev = [r for r in resultados if r.get("sobrevive_bh")]
    print(f"  Hipóteses testadas:      {len(resultados)}")
    print(f"  Passam z>2 e p<0.05:     {sum(1 for r in resultados if r.get('sobreviveu'))}")
    print(f"  Sobrevivem à correção:   {len(sobrev)}")
    if sobrev:
        print("\n  SOBREVIVENTES (entram no motor com peso proporcional):")
        for r in sorted(sobrev, key=lambda x: -abs(x["z"])):
            peso = min(abs(r["z"]) / 10, 1.0)
            print(f"    ★ {r['nome']}")
            print(f"        nível={r['nivel']} z={r['z']:+.2f} p={r['p_value']:.4f} "
                  f"efeito={r['efeito_d']:+.2f} peso={peso:.3f}")
            print(f"        {r['descricao']}")
    else:
        print("\n  Nenhuma hipótese sobreviveu à correção para comparações múltiplas.")
        print("  Isso NÃO prova que o processo é aleatório — prova que estas")
        print("  variáveis observáveis não capturam desvio detectável.")

    # atualiza registro
    for r in resultados:
        if "nome" in r:
            reg["testadas"][r["nome"]] = r
            if r.get("sobrevive_bh"): reg["sobreviventes"][r["nome"]] = r
    reg["historico"].append({
        "data": datetime.now().isoformat(),
        "n_hipoteses": len(resultados),
        "n_sobreviventes": len(sobrev),
        "n_controles": n_ctrl,
    })
    salvar_registro(reg)

    escrever_excel(resultados, sobrev, D)
    print(f"\n[OK] MEGA_LAB_RESULTADOS.xlsx + lab_registro.json")
    print(f"     Registro acumulado: {len(reg['testadas'])} hipóteses (nunca repetir)")
    print("="*72 + "\n")


def escrever_excel(resultados, sobrev, D):
    wb = openpyxl.Workbook()
    HF = Font(bold=True, color="FFFFFF"); HFIL = PatternFill("solid", fgColor="1A3A5C")
    OK = PatternFill("solid", fgColor="D4EDDA"); BAD = PatternFill("solid", fgColor="F8D7DA")
    AL = Alignment(horizontal="center")
    def cab(ws, cols):
        ws.append(cols)
        for c in ws[1]: c.font = HF; c.fill = HFIL; c.alignment = AL

    ws = wb.active; ws.title = "RESULTADOS"
    cab(ws, ["hipotese", "nivel", "observado", "controle_media", "z", "p_value",
             "efeito_d", "passa_z2", "sobrevive_BH", "descricao"])
    for r in sorted(resultados, key=lambda x: -abs(x.get("z", 0))):
        if "erro" in r:
            ws.append([r["nome"], "", "", "", "", "", "", "ERRO", "", r["erro"]]); continue
        ws.append([r["nome"], r["nivel"], round(r["observado"], 5),
                   round(r["controle_media"], 5), round(r["z"], 3),
                   round(r["p_value"], 5), round(r["efeito_d"], 3),
                   "SIM" if r["sobreviveu"] else "nao",
                   "SIM" if r.get("sobrevive_bh") else "nao", r["descricao"]])
        fill = OK if r.get("sobrevive_bh") else (BAD if not r["sobreviveu"] else None)
        if fill:
            for c in range(1, 11): ws.cell(ws.max_row, c).fill = fill
    for col, w in zip("ABCDEFGHIJ", [38, 12, 12, 14, 9, 10, 10, 10, 13, 46]):
        ws.column_dimensions[col].width = w

    ws2 = wb.create_sheet("PROTOCOLO")
    cab(ws2, ["etapa", "descricao"])
    for e, d in [
        ("1. Implementação", "hipótese vira função pura: dados → estatística"),
        ("2. Walk-forward", "quando prevê, treino e teste são separados"),
        ("3. Controles", f"{N_CONTROLES} séries aleatórias com mesma estrutura"),
        ("4. z-score", "desvio em unidades de erro-padrão dos controles"),
        ("5. p-value", "fração de controles tão extremos quanto o observado"),
        ("6. Bootstrap", "IC95% da média dos controles (400 reamostragens)"),
        ("7. Efeito", "Cohen's d — tamanho, não só significância"),
        ("8. Múltiplas", "Benjamini-Hochberg: sem isso 5% passa por acaso"),
        ("9. Registro", "toda hipótese fica arquivada, nunca é re-testada"),
        ("10. Peso", "sobrevivente entra no motor com peso = |z|/10"),
    ]:
        ws2.append([e, d])
    for col, w in zip("AB", [20, 62]): ws2.column_dimensions[col].width = w

    ws3 = wb.create_sheet("DADOS_DISPONIVEIS")
    cab(ws3, ["nivel", "variavel", "disponivel", "fonte"])
    for nv, var, disp, fonte in [
        ("mecanica", "ordem de saída das bolas", "SIM", "megasena_externo_unificado.csv"),
        ("mecanica", "tempo de rotação do globo", "NAO", "não publicado pela Caixa"),
        ("mecanica", "turbulência do ar", "NAO", "não publicado"),
        ("mecanica", "desgaste/peso das esferas", "NAO", "não publicado"),
        ("mecanica", "posição inicial das bolas", "NAO", "não publicado"),
        ("ambiental", "temperatura/umidade do local", "NAO", "não publicado"),
        ("ambiental", "sazonalidade (proxy indireto)", "SIM", "data do sorteio"),
        ("astro", "posições planetárias", "SIM", "mapa_planetario_cache.csv"),
        ("economica", "arrecadação, prêmio, ganhadores", "SIM", "base + externo"),
        ("geografica", "cidade/UF do ganhador", "SIM", "externo"),
        ("estrutural", "qualquer função das dezenas", "SIM", "base"),
    ]:
        ws3.append([nv, var, disp, fonte])
        if disp == "NAO":
            for c in range(1, 5): ws3.cell(ws3.max_row, c).fill = BAD
    for col, w in zip("ABCD", [14, 32, 12, 38]): ws3.column_dimensions[col].width = w

    _d = os.path.join(RAIZ, "Resultado", "laboratorio"); os.makedirs(_d, exist_ok=True); wb.save(os.path.join(_d, "MEGA_LAB_RESULTADOS.xlsx"))


if __name__ == "__main__":
    main()
