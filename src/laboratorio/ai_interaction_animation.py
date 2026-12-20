# ai_interaction_animation.py

import logging
import pandas as pd
import numpy as np
import json
import os
import uuid # Para IDs de exportação
import datetime # Para timestamps
from pattern_manager import PatternManager # Para acessar padrões salvos
from ai_model import AIModel # Importa o AIModel
from analysis_engine import AnalysisEngine # Importa o AnalysisEngine
from scipy.spatial.distance import pdist, squareform # Para heurística de cluster
from scipy.cluster.hierarchy import fcluster, linkage # Para heurística de cluster

# Configuração de Logging para este módulo
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s: %(message)s')

# --- Paths ---
PASTA_DADOS_TREINO_IA = "dados_treino_ia"
os.makedirs(PASTA_DADOS_TREINO_IA, exist_ok=True)

# --- Constantes da Matriz Mega Sena (para Feature Engineering) ---
MATRIX_ROWS = 6
MATRIX_COLS = 10
TOTAL_NUMBERS = 60

class AIInteractionAnimation:
    """
    Gerencia a interação entre a tela de animação e os modelos de IA
    para exportação de dados de padrões e sugestão de novos padrões.
    """
    def __init__(self, pattern_manager_instance):
        """
        Inicializa o AIInteractionAnimation.
        Args:
            pattern_manager_instance: Uma instância do PatternManager para acessar padrões.
        """
        self.pattern_manager = pattern_manager_instance
        self.ai_model = AIModel() # Instancia o modelo de IA
        self.analysis_engine = AnalysisEngine() # Instancia o AnalysisEngine
        self._last_suggested_pattern_id = None # Armazena o ID do último padrão sugerido pela IA
        logging.info("🤖 AIInteractionAnimation inicializado.")

    def _get_number_grid_coords(self, number):
        """
        Retorna as coordenadas (coluna, linha) de um número na matriz 6x10.
        """
        if 1 <= number <= TOTAL_NUMBERS:
            col_idx = (number - 1) % MATRIX_COLS
            row_idx = (number - 1) // MATRIX_COLS
            # Ajusta as coordenadas para centralizar os números na "célula"
            return (float(col_idx) + 0.5, float(MATRIX_ROWS - 1 - row_idx) + 0.5) # Retorna float para consistência
        return None

    def export_for_ai_training(self, df_full_data, patterns_to_export=None):
        """
        Exporta os padrões e marcações criados pelo usuário para um formato
        que possa ser usado para treinar modelos de IA.
        Args:
            df_full_data (pd.DataFrame): O DataFrame completo com todos os concursos.
                                         Necessário para buscar resultados de concursos.
            patterns_to_export (list, optional): Uma lista de dicionários de padrões
                                                 para exportar. Se None, exporta todos
                                                 os padrões salvos no DB.
                                                 Permite seleção granular de padrões.
        Returns:
            bool: True se os dados foram exportados com sucesso, False caso contrário.
        """
        try:
            # Se patterns_to_export não for fornecido, carrega todos os padrões do DB
            if patterns_to_export is None:
                all_patterns = self.pattern_manager.load_patterns_from_db()
            else:
                # Caso contrário, usa a lista de padrões fornecida (seleção granular)
                all_patterns = patterns_to_export 

            if not all_patterns:
                logging.warning("Nenhum padrão encontrado para exportar para treino de IA.")
                return False

            processed_data = []
            for pattern in all_patterns:
                # --- Transformação de Dados (Feature Engineering para IA Abstrata) ---
                
                # 1. Representação Matricial (6x10 de 0s e 1s ou intensidade)
                # Cria uma matriz vazia e "desenha" o padrão nela
                matrix_representation = np.zeros((MATRIX_ROWS, MATRIX_COLS), dtype=float)

                # Coordenadas do padrão podem vir como lista de tuplas ou dicionário para círculo
                coords = pattern.get('coordinates')
                p_type = pattern.get('type')

                # Desserializa as coordenadas se forem uma string JSON
                if isinstance(coords, str):
                    try:
                        coords = json.loads(coords)
                    except json.JSONDecodeError:
                        logging.error(f"Erro ao desserializar coordenadas para o padrão {pattern.get('id', 'N/A')}. Ignorando.")
                        continue
                
                if p_type == 'line' and isinstance(coords, list) and len(coords) == 2:
                    (x1, y1), (x2, y2) = coords
                    # Desenha uma linha discretizada na matriz
                    # Usar np.linspace para obter pontos ao longo da linha
                    num_points_on_line = 20 # Mais pontos para uma representação mais densa
                    xs_line = np.linspace(x1, x2, num_points_on_line)
                    ys_line = np.linspace(y1, y2, num_points_on_line)
                    for x, y in zip(xs_line, ys_line):
                        # Mapeia coordenadas do plot para índices da matriz
                        px = int(round(x - 0.5)) # Ajusta para índice da coluna
                        py = int(round(MATRIX_ROWS - 1 - (y - 0.5))) # Ajusta para índice da linha
                        if 0 <= py < MATRIX_ROWS and 0 <= px < MATRIX_COLS:
                            matrix_representation[py, px] = 1.0 # Marca com 1
                    
                elif p_type == 'area' and isinstance(coords, list) and len(coords) == 2:
                    (x1, y1), (x2, y2) = coords
                    # Ajusta para índices da matriz
                    x_min_idx, x_max_idx = int(np.floor(min(x1, x2) - 0.5)), int(np.ceil(max(x1, x2) - 0.5))
                    y_min_idx, y_max_idx = int(np.floor(MATRIX_ROWS - 1 - (max(y1, y2) - 0.5))), int(np.ceil(MATRIX_ROWS - 1 - (min(y1, y2) - 0.5)))
                    
                    x_min_idx = max(0, x_min_idx)
                    x_max_idx = min(MATRIX_COLS - 1, x_max_idx)
                    y_min_idx = max(0, y_min_idx)
                    y_max_idx = min(MATRIX_ROWS - 1, y_max_idx)

                    if x_min_idx <= x_max_idx and y_min_idx <= y_max_idx:
                        matrix_representation[y_min_idx:y_max_idx+1, x_min_idx:x_max_idx+1] = 1.0

                elif p_type == 'circle':
                    center_x, center_y, radius = 0, 0, 0
                    if isinstance(coords, dict) and 'center' in coords and 'radius' in coords:
                        center_x, center_y = coords['center']
                        radius = coords['radius']
                    elif isinstance(coords, list) and len(coords) == 1 and len(coords[0]) == 3:
                        center_x, center_y, radius = coords[0]

                    if radius > 0:
                        for r_idx in range(MATRIX_ROWS):
                            for c_idx in range(MATRIX_COLS):
                                # Converte o centro do pixel para as coordenadas do plot para comparação
                                pixel_center_x_plot = c_idx + 0.5
                                pixel_center_y_plot = MATRIX_ROWS - 1 - r_idx + 0.5
                                
                                dist = np.sqrt((pixel_center_x_plot - center_x)**2 + (pixel_center_y_plot - center_y)**2)
                                if dist <= radius:
                                    matrix_representation[r_idx, c_idx] = 1.0

                elif p_type == 'free' and isinstance(coords, list) and len(coords) >= 2:
                    # Para freehand, marcamos os pixels mais próximos dos pontos do caminho
                    for x, y in coords:
                        px = int(round(x - 0.5))
                        py = int(round(MATRIX_ROWS - 1 - (y - 0.5)))
                        if 0 <= py < MATRIX_ROWS and 0 <= px < MATRIX_COLS:
                            matrix_representation[py, px] = 1.0
                
                # 2. Features Geométricas
                geometric_features = {
                    "center_x": 0.0, "center_y": 0.0,
                    "width": 0.0, "height": 0.0,
                    "area": 0.0, "aspect_ratio": 0.0,
                    "complexity": 0.0 # Ex: número de pontos para freehand, ou perímetro
                }

                if coords:
                    # Garantir que coords é uma lista de tuplas para cálculo de xs, ys
                    if isinstance(coords, dict) and 'center' in coords:
                        xs = [coords['center'][0]]
                        ys = [coords['center'][1]]
                    elif isinstance(coords, list):
                        # Filtrar para garantir que são tuplas de coordenadas válidas
                        xs = [c[0] for c in coords if isinstance(c, (list, tuple)) and len(c) >= 2]
                        ys = [c[1] for c in coords if isinstance(c, (list, tuple)) and len(c) >= 2]
                    else:
                        xs, ys = [], []
                    
                    if xs and ys:
                        geometric_features["center_x"] = np.mean(xs)
                        geometric_features["center_y"] = np.mean(ys)
                        
                        # Para linha e freehand, width/height é do bounding box
                        if len(xs) > 1:
                            geometric_features["width"] = max(xs) - min(xs)
                            geometric_features["height"] = max(ys) - min(ys)
                        elif len(xs) == 1: # Ponto único ou centro de círculo
                             geometric_features["width"] = 0.0
                             geometric_features["height"] = 0.0
                        
                        if geometric_features["width"] > 0 and geometric_features["height"] > 0:
                            geometric_features["aspect_ratio"] = geometric_features["width"] / geometric_features["height"]
                        else:
                            geometric_features["aspect_ratio"] = 0.0 # Evita divisão por zero
                        
                        if p_type == 'circle' and isinstance(coords, dict) and 'radius' in coords:
                            geometric_features["area"] = np.pi * (coords['radius'] ** 2)
                        elif p_type == 'area':
                            geometric_features["area"] = geometric_features["width"] * geometric_features["height"]
                        
                        geometric_features["complexity"] = len(xs) if p_type == 'free' else 1 # Simplesmente o número de pontos ou 1 para formas simples

                # 3. Features de Interseção
                intersection_features = {
                    "num_hits": 0, # Quantos números sorteados caíram no padrão
                    "hit_ratio": 0.0 # Proporção de números sorteados no padrão
                }
                
                contest_results = self.analysis_engine._get_contest_results(pattern['contest_num'], df_full_data)
                if contest_results:
                    hits = 0
                    # Para cada número sorteado, verifica se ele está dentro do padrão
                    for num_sorted in contest_results:
                        # Acessa a lógica de verificação de ocorrência do AnalysisEngine
                        is_hit, _ = self.analysis_engine.evaluate_pattern_occurrence(pattern, {'Concurso': pattern['contest_num'], 'Resultado': [num_sorted]})
                        if is_hit:
                            hits += 1
                    intersection_features["num_hits"] = hits
                    intersection_features["hit_ratio"] = hits / len(contest_results) if len(contest_results) > 0 else 0.0


                # 4. Features Contextuais
                contest_num = pattern['contest_num']
                # Exemplo de feature contextual: dia da semana do concurso
                contest_date_features = {}
                try:
                    # Assumindo que 'timestamp' está no formato ISO (YYYY-MM-DDTHH:MM:SS.mmmmmm)
                    dt_object = datetime.datetime.fromisoformat(pattern['timestamp'])
                    contest_date_features['day_of_week'] = dt_object.weekday() # 0=Monday, 6=Sunday
                    contest_date_features['month'] = dt_object.month
                    contest_date_features['year'] = dt_object.year
                except (ValueError, TypeError):
                    logging.warning(f"Não foi possível parsear timestamp '{pattern['timestamp']}' para features de data.")
                    contest_date_features = {'day_of_week': -1, 'month': -1, 'year': -1} # Valores sentinela

                # 5. Metadados
                confidence = pattern['confidence']
                pattern_type = pattern['type']
                tags = pattern['tags'] # Lista de strings

                # Transformar tags para um formato numérico (ex: one-hot encoding para tags conhecidas)
                # Para um exemplo real, teríamos um vocabulário fixo de tags.
                known_tags = ["energia", "fluxo", "sorte", "cluster", "tendencia", "ia_sugestao", "aleatorio", "par", "impar", "central", "diagonal"]
                tags_vector = [1 if tag.lower() in [t.lower() for t in tags] else 0 for tag in known_tags] # Garante case-insensitivity

                processed_data.append({
                    "id": pattern['id'],
                    "contest_num": contest_num,
                    "type": pattern_type, # Manter string para análise
                    "confidence": confidence,
                    "matrix_representation": matrix_representation.flatten().tolist(), # Achata para 1D e converte para lista
                    "geometric_features": geometric_features, # Dicionário de features
                    "intersection_features": intersection_features, # Dicionário de features
                    "tags_vector": tags_vector, # Lista de 0s e 1s
                    "hypothesis": pattern['hypothesis'], # Manter hipótese para referência
                    "timestamp": pattern['timestamp'],
                    "contest_date_features": contest_date_features, # Novas features de data
                    "ai_feedback": pattern.get('ai_feedback', None) # Inclui feedback da IA
                })
            
            if not processed_data:
                logging.warning("Nenhum dado processado para exportar.")
                return False

            # --- Formato de Saída: CSV/Parquet (para dados tabulares) ---
            df_export = pd.DataFrame(processed_data)
            
            # Achatar dicionários de features em colunas separadas
            geometric_df = pd.json_normalize(df_export['geometric_features'])
            intersection_df = pd.json_normalize(df_export['intersection_features'])
            date_features_df = pd.json_normalize(df_export['contest_date_features']) # Achata features de data
            
            df_export = pd.concat([
                df_export.drop(columns=['geometric_features', 'intersection_features', 'contest_date_features']),
                geometric_df,
                intersection_df,
                date_features_df
            ], axis=1)

            # Converte listas para strings JSON para salvar em CSV/Parquet (se necessário, para tags_vector e matrix_representation)
            df_export['tags_vector'] = df_export['tags_vector'].apply(json.dumps)
            df_export['matrix_representation'] = df_export['matrix_representation'].apply(json.dumps)

            # Salva em CSV
            export_filename_csv = os.path.join(PASTA_DADOS_TREINO_IA, f"patterns_for_ai_{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}.csv")
            df_export.to_csv(export_filename_csv, index=False)
            logging.info(f"✔️ Dados de padrões exportados para treino de IA (CSV): {export_filename_csv}")

            return True

        except Exception as e:
            logging.error(f"❌ Erro ao exportar dados para treino de IA: {e}")
            return False

    def suggest_patterns_with_ai(self, current_contest_data):
        """
        Sugere padrões com base em heurísticas e dados do concurso atual.
        Substitui a lógica de simulação por regras mais sofisticadas.
        Args:
            current_contest_data (pd.Series): Dados do concurso atual.
        Returns:
            list: Uma lista de padrões sugeridos pela IA (dicionários).
        """
        logging.info("🤖 Gerando sugestões de padrões com heurísticas de IA.")
        suggested_patterns = []
        
        if current_contest_data is None or 'Resultado' not in current_contest_data:
            logging.warning("Dados do concurso atual inválidos para sugerir padrões de IA.")
            return []

        current_numbers = sorted(current_contest_data['Resultado'])
        contest_num = current_contest_data['Concurso']

        # --- Heurística 1: Clusters de números (círculos) ---
        # Tenta encontrar agrupamentos de 3 ou mais números próximos
        coords_numbers = [self._get_number_grid_coords(n) for n in current_numbers if self._get_number_grid_coords(n) is not None]
        
        if len(coords_numbers) >= 3:
            # Calcula a distância euclidiana entre todos os pares de números
            distances = pdist(coords_numbers)
            # Realiza o agrupamento hierárquico
            linkage_matrix = linkage(distances, method='single') # Single-linkage para agrupar vizinhos próximos
            
            # Define um limiar de distância para formar clusters (ajuste conforme necessário)
            # Este limiar define o quão próximos os pontos precisam estar para serem considerados no mesmo cluster
            cluster_threshold = 2.0 # Distância máxima entre os pontos para formar um cluster

            clusters = fcluster(linkage_matrix, cluster_threshold, criterion='distance')
            
            for cluster_id in np.unique(clusters):
                cluster_points = [coords_numbers[i] for i, c_id in enumerate(clusters) if c_id == cluster_id]
                if len(cluster_points) >= 3: # Considera um cluster se tiver 3 ou mais números
                    # Calcula o centro e o raio aproximado do cluster
                    center_x = np.mean([p[0] for p in cluster_points])
                    center_y = np.mean([p[1] for p in cluster_points])
                    
                    # Raio é a maior distância de um ponto do cluster ao centro
                    radius = max([np.sqrt((p[0] - center_x)**2 + (p[1] - center_y)**2) for p in cluster_points])
                    radius = max(radius, 0.5) # Garante um raio mínimo

                    suggested_patterns.append({
                        "id": uuid.uuid4().hex,
                        "type": "circle",
                        "coordinates": [(center_x, center_y, radius)],
                        "hypothesis": "Sugestão IA: Cluster de Números Próximos",
                        "tags": ["IA_sugestao", "cluster", "proximidade"],
                        "confidence": min(5, len(cluster_points)), # Confiança baseada no tamanho do cluster
                        "contest_num": contest_num,
                        "timestamp": datetime.datetime.now().isoformat(),
                        "user_id": "AI_Heuristica"
                    })

        # --- Heurística 2: Linhas e Diagonais (linhas) ---
        # Verifica se 3 ou mais números formam uma linha reta ou diagonal
        # Simplificado: verifica linhas horizontais, verticais e diagonais principais
        
        # Horizontal
        for row_idx in range(MATRIX_ROWS):
            numbers_in_row = []
            for num in current_numbers:
                coords = self._get_number_grid_coords(num)
                if coords and int(coords[1] - 0.5) == (MATRIX_ROWS - 1 - row_idx): # Ajusta para o índice da linha da matriz
                    numbers_in_row.append(num)

            if len(numbers_in_row) >= 3:
                # Ordena por coluna para pegar os extremos
                sorted_coords = sorted([self._get_number_grid_coords(n) for n in numbers_in_row], key=lambda x: x[0])
                if len(sorted_coords) >= 2:
                    start_point = sorted_coords[0]
                    end_point = sorted_coords[-1]
                    suggested_patterns.append({
                        "id": uuid.uuid4().hex,
                        "type": "line",
                        "coordinates": [start_point, end_point],
                        "hypothesis": f"Sugestão IA: Linha Horizontal na Linha {row_idx+1}",
                        "tags": ["IA_sugestao", "linha", "horizontal"],
                        "confidence": min(5, len(numbers_in_row)),
                        "contest_num": contest_num,
                        "timestamp": datetime.datetime.now().isoformat(),
                        "user_id": "AI_Heuristica"
                    })
        
        # Vertical
        for col_idx in range(MATRIX_COLS):
            numbers_in_col = []
            for num in current_numbers:
                coords = self._get_number_grid_coords(num)
                if coords and int(coords[0] - 0.5) == col_idx:
                    numbers_in_col.append(num)

            if len(numbers_in_col) >= 3:
                # Ordena por linha para pegar os extremos
                sorted_coords = sorted([self._get_number_grid_coords(n) for n in numbers_in_col], key=lambda x: x[1])
                if len(sorted_coords) >= 2:
                    start_point = sorted_coords[0]
                    end_point = sorted_coords[-1]
                    suggested_patterns.append({
                        "id": uuid.uuid4().hex,
                        "type": "line",
                        "coordinates": [start_point, end_point],
                        "hypothesis": f"Sugestão IA: Linha Vertical na Coluna {col_idx+1}",
                        "tags": ["IA_sugestao", "linha", "vertical"],
                        "confidence": min(5, len(numbers_in_col)),
                        "contest_num": contest_num,
                        "timestamp": datetime.datetime.now().isoformat(),
                        "user_id": "AI_Heuristica"
                    })

        # Diagonais (exemplo simplificado: apenas as principais)
        # Diagonal principal (top-left to bottom-right)
        diag1_numbers = []
        for r_idx in range(MATRIX_ROWS):
            c_idx = r_idx # Para diagonal principal (0,0), (1,1), etc.
            if 0 <= c_idx < MATRIX_COLS:
                num_at_coords = (MATRIX_ROWS - 1 - r_idx) * MATRIX_COLS + c_idx + 1
                if num_at_coords in current_numbers:
                    diag1_numbers.append(num_at_coords)
        if len(diag1_numbers) >= 3:
            start_point = self._get_number_grid_coords(diag1_numbers[0])
            end_point = self._get_number_grid_coords(diag1_numbers[-1])
            suggested_patterns.append({
                "id": uuid.uuid4().hex,
                "type": "line",
                "coordinates": [start_point, end_point],
                "hypothesis": "Sugestão IA: Diagonal Principal (Esquerda-Topo para Direita-Baixo)",
                "tags": ["IA_sugestao", "linha", "diagonal"],
                "confidence": min(5, len(diag1_numbers)),
                "contest_num": contest_num,
                "timestamp": datetime.datetime.now().isoformat(),
                "user_id": "AI_Heuristica"
            })

        # Diagonal secundária (top-right to bottom-left)
        diag2_numbers = []
        for r_idx in range(MATRIX_ROWS):
            c_idx = MATRIX_COLS - 1 - r_idx # Para diagonal secundária (0,9), (1,8), etc.
            if 0 <= c_idx < MATRIX_COLS:
                num_at_coords = (MATRIX_ROWS - 1 - r_idx) * MATRIX_COLS + c_idx + 1
                if num_at_coords in current_numbers:
                    diag2_numbers.append(num_at_coords)
        if len(diag2_numbers) >= 3:
            start_point = self._get_number_grid_coords(diag2_numbers[0])
            end_point = self._get_number_grid_coords(diag2_numbers[-1])
            suggested_patterns.append({
                "id": uuid.uuid4().hex,
                "type": "line",
                "coordinates": [start_point, end_point],
                "hypothesis": "Sugestão IA: Diagonal Secundária (Direita-Topo para Esquerda-Baixo)",
                "tags": ["IA_sugestao", "linha", "diagonal"],
                "confidence": min(5, len(diag2_numbers)),
                "contest_num": contest_num,
                "timestamp": datetime.datetime.now().isoformat(),
                "user_id": "AI_Heuristica"
            })

        # --- Heurística 3: Números Quentes/Frios (áreas ou círculos) ---
        # Esta heurística precisaria de dados históricos de frequência.
        # Por enquanto, vamos simular com base em números aleatórios ou uma lógica simples.
        
        # Simula um "número quente" (aparece com frequência)
        if np.random.rand() < 0.3: # 30% de chance de sugerir um padrão de número quente
            hot_number = np.random.choice(current_numbers) # Escolhe um dos números sorteados como "quente"
            hot_coords = self._get_number_grid_coords(hot_number)
            if hot_coords:
                suggested_patterns.append({
                    "id": uuid.uuid4().hex,
                    "type": "circle",
                    "coordinates": [(hot_coords[0], hot_coords[1], 1.0)], # Círculo pequeno ao redor do número
                    "hypothesis": f"Sugestão IA: Zona de Atividade do Número Quente {hot_number}",
                    "tags": ["IA_sugestao", "quente", "frequencia"],
                    "confidence": 4,
                    "contest_num": contest_num,
                    "timestamp": datetime.datetime.now().isoformat(),
                    "user_id": "AI_Heuristica"
                })

        # Simula um "número frio" (atrasado)
        if np.random.rand() < 0.2: # 20% de chance de sugerir um padrão de número frio
            # Escolhe um número que NÃO está no concurso atual
            available_numbers = [n for n in range(1, TOTAL_NUMBERS + 1) if n not in current_numbers]
            if available_numbers:
                cold_number = np.random.choice(available_numbers) 
                cold_coords = self._get_number_grid_coords(cold_number)
                if cold_coords:
                    suggested_patterns.append({
                        "id": uuid.uuid4().hex,
                        "type": "area",
                        "coordinates": [(cold_coords[0]-0.5, cold_coords[1]-0.5), (cold_coords[0]+0.5, cold_coords[1]+0.5)], # Pequena área ao redor
                        "hypothesis": f"Sugestão IA: Região de Potencial do Número Frio {cold_number}",
                        "tags": ["IA_sugestao", "frio", "atraso"],
                        "confidence": 3,
                        "contest_num": contest_num,
                        "timestamp": datetime.datetime.now().isoformat(),
                        "user_id": "AI_Heuristica"
                    })

        # --- Heurística 4: Reaproveitar Padrões de Sorteios Anteriores (se houver) ---
        # Pega alguns padrões que foram salvos e os "sugere" novamente.
        # Em um cenário real, isso seria baseado no desempenho passado.
        saved_patterns = self.pattern_manager.load_patterns_from_db()
        if saved_patterns and np.random.rand() < 0.15: # 15% de chance de reaproveitar um padrão
            reused_pattern = np.random.choice(saved_patterns)
            # Cria uma nova instância do padrão com um novo ID e timestamp
            suggested_patterns.append({
                "id": uuid.uuid4().hex,
                "type": reused_pattern['type'],
                "coordinates": reused_pattern['coordinates'], # Mantém as coordenadas originais
                "hypothesis": f"Sugestão IA: Padrão Reutilizado '{reused_pattern['hypothesis']}'",
                "tags": ["IA_sugestao", "reuso", "historico"] + reused_pattern['tags'],
                "confidence": max(3, reused_pattern['confidence'] - 1), # Levemente menor confiança por ser reuso
                "contest_num": contest_num,
                "timestamp": datetime.datetime.now().isoformat(),
                "user_id": "AI_Heuristica"
            })

        # Armazena o ID do último padrão sugerido (se houver) para o feedback
        if suggested_patterns:
            self._last_suggested_pattern_id = suggested_patterns[-1]['id']
        else:
            self._last_suggested_pattern_id = None

        logging.info(f"🤖 IA sugeriu {len(suggested_patterns)} padrões com base em heurísticas.")
        return suggested_patterns

    def get_last_suggested_pattern_id(self):
        """Retorna o ID do último padrão sugerido pela IA."""
        return self._last_suggested_pattern_id

    def record_ai_feedback(self, pattern_id, feedback_type):
        """
        Registra o feedback do usuário sobre um padrão sugerido pela IA.
        Args:
            pattern_id (str): O ID do padrão da IA.
            feedback_type (str): O tipo de feedback ('like' ou 'dislike').
        """
        logging.info(f"Feedback AI recebido para padrão {pattern_id}: {feedback_type}")
        self.pattern_manager.record_ai_feedback(pattern_id, feedback_type)
        # Em uma implementação real, este feedback seria usado para retreinar ou ajustar o modelo de IA.


    def evaluate_patterns(self, df_data, patterns_to_evaluate=None):
        """
        Avalia a performance de padrões (manuais ou IA) em concursos passados.
        Args:
            df_data (pd.DataFrame): DataFrame completo dos concursos.
            patterns_to_evaluate (list, optional): Uma lista de dicionários de padrões
                                                  para avaliar. Se None, avalia todos
                                                  os padrões salvos e sugeridos pela IA.
                                                  Permite seleção granular de padrões.
        Returns:
            dict: Métricas de avaliação dos padrões.
        """
        logging.info("📊 Avaliando padrões.")
        
        evaluation_results = {
            "total_patterns_evaluated": 0,
            "average_hits_per_occurrence": 0.0,
            "pattern_type_summary": {} # Ex: {'line': {'total_patterns': X, 'total_hits': Y, 'hit_rate_overall': Z}}
        }

        try:
            if patterns_to_evaluate is None:
                all_patterns = self.pattern_manager.load_patterns_from_db()
                # Não sugerimos padrões aqui para avaliação, apenas os salvos.
                patterns_to_evaluate_final = all_patterns
            else:
                patterns_to_evaluate_final = patterns_to_evaluate

            evaluation_results["total_patterns_evaluated"] = len(patterns_to_evaluate_final)

            if not patterns_to_evaluate_final:
                logging.warning("Nenhum padrão para avaliar.")
                return evaluation_results

            total_hits_across_all_patterns = 0
            total_occurrences_across_all_patterns = 0
            
            # Dicionário para armazenar dados por tipo de padrão
            pattern_type_data = {} # {'type': {'total_hits': X, 'total_occurrences': Y, 'total_numbers_in_occurrences': Z}}

            for pattern in patterns_to_evaluate_final:
                pattern_type = pattern['type']
                if pattern_type not in pattern_type_data:
                    pattern_type_data[pattern_type] = {'total_hits': 0, 'total_occurrences': 0, 'total_numbers_in_occurrences': 0}
                
                # Para cada padrão, verificar sua ocorrência em *todos* os concursos relevantes.
                for contest_index, contest_row in df_data.iterrows():
                    is_occurrence, num_hits = self.analysis_engine.evaluate_pattern_occurrence(pattern, contest_row)
                    if is_occurrence:
                        total_occurrences_across_all_patterns += 1
                        total_hits_across_all_patterns += num_hits
                        
                        pattern_type_data[pattern_type]['total_occurrences'] += 1
                        pattern_type_data[pattern_type]['total_hits'] += num_hits
                        pattern_type_data[pattern_type]['total_numbers_in_occurrences'] += len(contest_row['Resultado'])


            if total_occurrences_across_all_patterns > 0:
                evaluation_results["average_hits_per_occurrence"] = total_hits_across_all_patterns / total_occurrences_across_all_patterns
            
            # Calcula métricas por tipo de padrão
            for p_type, data in pattern_type_data.items():
                avg_hits_per_occurrence = data['total_hits'] / data['total_occurrences'] if data['total_occurrences'] > 0 else 0.0
                hit_rate_overall = data['total_hits'] / data['total_numbers_in_occurrences'] if data['total_numbers_in_occurrences'] > 0 else 0.0
                
                evaluation_results["pattern_type_summary"][p_type] = {
                    'total_patterns_of_type': data['total_occurrences'], # Ocorrências, não o número de padrões únicos
                    'total_hits': data['total_hits'],
                    'avg_hits_per_occurrence': avg_hits_per_occurrence,
                    'hit_rate_overall': hit_rate_overall
                }

            logging.info(f"📊 Avaliação de padrões concluída: {evaluation_results}")
            return evaluation_results

        except Exception as e:
            logging.error(f"❌ Erro ao avaliar padrões: {e}")
            return evaluation_results # Retorna resultados parciais ou vazios em caso de erro

    def reapply_on_new_contests(self, df_data, patterns_to_reapply=None):
        """
        Aplica os padrões identificados (manualmente ou por IA) em novos concursos
        para prever resultados ou identificar ocorrências.
        Args:
            df_data (pd.DataFrame): DataFrame completo dos concursos, incluindo os novos.
            patterns_to_reapply (list, optional): Uma lista de dicionários de padrões
                                                  para reaplicar. Se None, reaplica todos
                                                  os padrões salvos.
                                                  Permite seleção granular de padrões.
        Returns:
            list: Lista de ocorrências de padrões em novos concursos, incluindo sugestões/alertas.
        """
        logging.info("🔍 Reaplicando padrões em novos concursos.")
        
        reapplied_occurrences = []
        try:
            # Simula a obtenção de "novos concursos"
            # Em um cenário real, o DataHandler forneceria isso
            num_new_contests_to_check = 5
            if len(df_data) > num_new_contests_to_check:
                new_contests = df_data.iloc[-num_new_contests_to_check:]
            else:
                new_contests = df_data

            if patterns_to_reapply is None:
                all_patterns = self.pattern_manager.load_patterns_from_db()
                # Opcional: Adicionar padrões sugeridos pela IA para reaplicação
                # ai_suggested_patterns = self.suggest_patterns_with_ai(new_contests.iloc[-1])
                # all_patterns.extend(ai_suggested_patterns)
            else:
                all_patterns = patterns_to_reapply

            if not all_patterns:
                logging.warning("Nenhum padrão salvo ou sugerido para reaplicar.")
                return []

            for contest_index, contest_row in new_contests.iterrows():
                for pattern in all_patterns:
                    # Delega a detecção de ocorrência ao AnalysisEngine
                    is_occurrence, num_hits = self.analysis_engine.evaluate_pattern_occurrence(pattern, contest_row)
                    
                    if is_occurrence:
                        occurrence_data = {
                            "contest_num": contest_row['Concurso'],
                            "pattern_id": pattern.get('id', 'N/A'),
                            "pattern_type": pattern['type'],
                            "hypothesis": pattern['hypothesis'],
                            "detected_numbers": contest_row['Resultado'], # Todos os números do concurso
                            "hits_in_pattern": num_hits, # Quantos números caíram no padrão
                            "timestamp": datetime.datetime.now().isoformat()
                        }
                        reapplied_occurrences.append(occurrence_data)
                        logging.info(f"Padrão '{pattern['type']}' detectado no concurso {contest_row['Concurso']} com {num_hits} acertos.")

                        # --- Geração de Sugestões/Alertas (Placeholder a ser aprimorado) ---
                        alert_message = f"🚨 ALERTA: Padrão '{pattern['hypothesis']}' detectado no Concurso {contest_row['Concurso']}! Números: {contest_row['Resultado']}. Acertos no padrão: {num_hits}."
                        logging.info(alert_message)
                        # Em uma implementação real, isso poderia acionar um pop-up na UI, um som, etc.
                        # messagebox.showinfo("Padrão Detectado!", alert_message) # Descomentar para testar pop-up

            # --- Relatório Formal (Placeholder a ser implementado no AnalysisEngine) ---
            if reapplied_occurrences:
                logging.info("Gerando relatório formal de reaplicação (funcionalidade em desenvolvimento no AnalysisEngine).")
                # self.analysis_engine.generate_reapplication_report(reapplied_occurrences)

            logging.info(f"🔍 Reaplicação concluída. {len(reapplied_occurrences)} ocorrências detectadas.")
            return reapplied_occurrences

        except Exception as e:
            logging.error(f"❌ Erro ao reaplicar padrões em novos concursos: {e}")
            return []

