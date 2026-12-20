# animation_renderer.py

import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle, ConnectionPatch, Polygon
from matplotlib.collections import PatchCollection
import numpy as np
import pandas as pd
import logging
from matplotlib.colors import LinearSegmentedColormap, Normalize
import time # Importar para simular o tempo para os efeitos

# --- Constantes da Matriz Mega Sena (6 linhas x 10 colunas) ---
MATRIX_ROWS = 6
MATRIX_COLS = 10
TOTAL_NUMBERS = 60

# Configuração de Logging para este módulo
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s: %(message)s')

class AnimationRenderer:
    """
    Responsável por renderizar a visualização abstrata da Mega Sena no Matplotlib.
    Gerencia o desenho dos números, anéis, trajetórias e manchas de marcação.
    """
    def __init__(self, ax, canvas=None):
        """
        Inicializa o renderizador com os eixos do Matplotlib e o canvas Tkinter.
        Args:
            ax: O objeto Axes do Matplotlib onde o desenho será feito.
            canvas: O objeto FigureCanvasTkAgg do Matplotlib para atualização.
                    Pode ser None inicialmente e definido depois com set_canvas.
        """
        self.ax = ax
        self.canvas = canvas
        self.numbers_matrix = np.arange(1, TOTAL_NUMBERS + 1).reshape(MATRIX_ROWS, MATRIX_COLS)
        self.number_positions = {}
        self._calculate_number_positions()

        self.current_numbers_circles = []
        self.inner_rings = []
        self.outer_rings = []
        self.trajectory_lines = []
        self.ia_markings_artists = []
        self.human_patterns_artists = []
        self.text_artists = []
        self.background_image = None # Para armazenar a imagem de fundo psicodélica

        colors = ["#4B0082", "#8A2BE2", "#DA70D6", "#00FFFF", "#00FF7F", "#FFFF00", "#FF4500"]
        self.frequency_cmap = LinearSegmentedColormap.from_list("psychedelic_freq", colors, N=256)
        self.norm = Normalize(vmin=0, vmax=60)
        self.trajectory_cmap = plt.get_cmap('plasma')
        self.df_data = None

        logging.info("🎨 AnimationRenderer inicializado.")

    def set_canvas(self, canvas):
        """Atualiza a referência do canvas."""
        self.canvas = canvas
        logging.debug("Canvas atualizado no AnimationRenderer.")

    def set_dataframe_for_range(self, df):
        """Define o DataFrame a ser usado para renderização (pode ser um subconjunto)."""
        self.df_data = df
        logging.info(f"DataFrame para renderização atualizado. Tamanho: {len(df)} concursos.")

    def _calculate_number_positions(self):
        """Calcula as posições (x, y) para cada número na matriz."""
        for row in range(MATRIX_ROWS):
            for col in range(MATRIX_COLS):
                number = self.numbers_matrix[row, col]
                self.number_positions[number] = (col + 0.5, row + 0.5)

    def _create_psychedelic_background(self, current_index, df):
        """
        Gera e exibe uma imagem de fundo psicodélica baseada na frequência dos números.
        A cor de cada ponto na matriz é determinada pela frequência de cada número na matriz.
        Args:
            current_index (int): O índice do concurso atual para calcular a frequência acumulada.
            df (pd.DataFrame): O DataFrame contendo os dados dos concursos.
        """
        try:
            # Obtém os números sorteados até o concurso atual
            past_results_df = df.iloc[:current_index + 1]
            
            # Conta a frequência de cada número
            all_numbers = np.concatenate(past_results_df['Resultado'].values)
            # np.bincount é mais eficiente para contagens de inteiros não-negativos
            number_counts = np.bincount(all_numbers, minlength=TOTAL_NUMBERS + 1)
            
            # Normaliza as frequências para usar como valores de cor
            max_freq = number_counts.max()
            if max_freq > 0:
                normalized_freqs = number_counts[1:] / max_freq # Ignora o índice 0
            else:
                normalized_freqs = np.zeros(TOTAL_NUMBERS)

            # Mapeia os 60 números para uma matriz 6x10
            psychedelic_matrix = np.zeros((MATRIX_ROWS, MATRIX_COLS))
            for i in range(TOTAL_NUMBERS):
                row = i // MATRIX_COLS
                col = i % MATRIX_COLS
                if row < MATRIX_ROWS and col < MATRIX_COLS:
                    psychedelic_matrix[row, col] = normalized_freqs[i]

            # Exibe a matriz como uma imagem de fundo com um colormap psicodélico
            self.background_image = self.ax.imshow(psychedelic_matrix, cmap='prism', aspect='auto', 
                                                extent=[0, MATRIX_COLS, MATRIX_ROWS, 0], alpha=0.5, zorder=0)
            logging.info("Fundo psicodélico renderizado com sucesso.")
        except Exception as e:
            logging.error(f"Erro ao criar o fundo psicodélico: {e}")

    def create_ripple_effect(self, result_numbers):
        """
        Gera e exibe o efeito de ondulação (ripple effect) na matriz.
        As ondulações são centradas nos números sorteados.
        Args:
            result_numbers (list): Lista de números sorteados.
        """
        try:
            ripple_radius_start = 0.5
            ripple_radius_end = 5.0
            num_frames = 10
            
            # Converte os números de 1 a 60 para coordenadas (x, y) na matriz 6x10
            def get_coords(number):
                number -= 1 # Converte para índice 0-59
                row = number // 10
                col = number % 10
                # Adiciona 0.5 para centralizar no quadrado da matriz
                return col + 0.5, row + 0.5

            # Cria as ondulações
            for number in result_numbers:
                if number in self.number_positions:
                    x, y = get_coords(number)
                    for i in range(num_frames):
                        alpha = 1.0 - (i / num_frames) # Ondulações desaparecem
                        radius = ripple_radius_start + (ripple_radius_end - ripple_radius_start) * (i / num_frames)
                        
                        # Desenha o círculo da ondulação
                        circle = plt.Circle((x, y), radius, color='white', fill=False, lw=2, alpha=alpha)
                        self.ax.add_patch(circle)
            logging.debug(f"Efeito de ondulação criado para {len(result_numbers)} números.")
        except Exception as e:
            logging.error(f"Erro ao criar o efeito de ondulação: {e}")


    def render_frame(self, current_index, df, display_options, patterns_to_draw):
        """
        Renderiza um único frame da animação no Matplotlib.
        Args:
            current_index (int): O índice do concurso atual a ser renderizado.
            df (pd.DataFrame): O DataFrame completo contendo os dados dos concursos.
            display_options (dict): Dicionário com opções de exibição.
            patterns_to_draw (list): Lista de padrões a serem desenhados.
        """
        try:
            if df.empty or current_index >= len(df) or current_index < 0:
                logging.warning("Dados do DataFrame vazios ou índice de concurso inválido para renderização.")
                self.ax.clear()
                self.ax.set_title("Nenhum dado disponível para renderizar.", color='white')
                if self.canvas:
                    self.canvas.draw_idle()
                return

            self.df_data = df
            current_contest_data = self.df_data.iloc[current_index]
            numbers_drawn = current_contest_data['Resultado']

            self.ax.clear()
            # A lógica de limpeza é feita após ax.clear(), mas as listas são esvaziadas para boa prática
            self.current_numbers_circles.clear()
            self.inner_rings.clear()
            self.outer_rings.clear()
            self.trajectory_lines.clear()
            self.ia_markings_artists.clear()
            self.human_patterns_artists.clear()
            self.text_artists.clear()

            self.ax.set_facecolor('#1a1a2e')
            self.ax.set_xticks(np.arange(0.5, MATRIX_COLS, 1))
            self.ax.set_yticks(np.arange(0.5, MATRIX_ROWS, 1))
            self.ax.set_xticklabels([])
            self.ax.set_yticklabels([])
            self.ax.grid(True, linestyle=':', color='gray', alpha=0.3)
            self.ax.set_xlim(0, MATRIX_COLS)
            self.ax.set_ylim(MATRIX_ROWS, 0)

            # Adiciona o fundo psicodélico se a opção estiver ativada.
            if display_options.get('show_psychedelic_background', False):
                self._create_psychedelic_background(current_index, df)

            # Adiciona o efeito de ondulação se a opção estiver ativada.
            if display_options.get('show_ripple_effect', False):
                self.create_ripple_effect(numbers_drawn)

            # Desenha os números da matriz de fundo (grade)
            for row in range(MATRIX_ROWS):
                for col in range(MATRIX_COLS):
                    num = self.numbers_matrix[row, col]
                    x, y = self.number_positions[num]
                    
                    text_color = 'white'
                    bg_color = '#3a3a5e'

                    rect = Rectangle((col, row), 1, 1, facecolor=bg_color, edgecolor='#5a5a7e', linewidth=0.5, zorder=0)
                    self.ax.add_patch(rect)

                    text_artist = self.ax.text(x, y, str(num), color=text_color,
                                 ha='center', va='center', fontsize=10, weight='bold', zorder=1)
                    self.text_artists.append(text_artist)

            # Desenha os números sorteados com efeitos visuais
            for num in numbers_drawn:
                if num in self.number_positions:
                    x, y = self.number_positions[num]

                    all_results = [item for sublist in self.df_data['Resultado'].iloc[:current_index+1].tolist() for item in sublist]
                    frequency = all_results.count(num)
                    normalized_freq = self.norm(frequency)
                    num_color = self.frequency_cmap(normalized_freq) if display_options.get('color_by_frequency', True) else '#FFD700'

                    glow_circle = Circle((x, y), 0.45, facecolor=num_color, alpha=0.8, edgecolor='none', zorder=2)
                    self.ax.add_patch(glow_circle)
                    self.current_numbers_circles.append(glow_circle)

                    text_artist = self.ax.text(x, y, str(num), color='black', ha='center', va='center', fontsize=10, weight='bold', zorder=3)
                    self.text_artists.append(text_artist)

            if display_options.get('show_inner_ring', True):
                self._draw_abstract_rings(numbers_drawn, ring_type='inner', color='#8A2BE2', alpha=0.2)
            if display_options.get('show_outer_ring', True):
                self._draw_abstract_rings(numbers_drawn, ring_type='outer', color='#00FFFF', alpha=0.1)

            if display_options.get('show_trajectory', True):
                self._draw_trajectory(current_index, self.df_data)

            self._draw_all_patterns(patterns_to_draw, display_options)

            self.ax.set_title(f"Concurso: {current_contest_data['Concurso']} - Data: {current_contest_data['Data'].strftime('%d/%m/%Y')}", color='white')
            
            if self.canvas:
                self.canvas.draw_idle()
                logging.debug(f"Frame do concurso {current_contest_data['Concurso']} renderizado e canvas atualizado.")

        except Exception as e:
            logging.error(f"Erro inesperado durante a renderização do frame: {e}")
            self.ax.clear()
            self.ax.set_title(f"Erro de renderização: {e}", color='red')
            if self.canvas:
                self.canvas.draw_idle()

    def _draw_abstract_rings(self, numbers, ring_type, color, alpha):
        """
        Desenha anéis abstratos (zonas de influência) ao redor dos números sorteados.
        """
        try:
            patches = []
            for num in numbers:
                if num in self.number_positions:
                    x, y = self.number_positions[num]
                    radius = 0.48 if ring_type == 'inner' else 0.55
                    circle = Circle((x, y), radius, facecolor=color, alpha=alpha, edgecolor='none', zorder=1)
                    patches.append(circle)
            
            if patches:
                collection = PatchCollection(patches, match_original=True)
                self.ax.add_collection(collection)
                if ring_type == 'inner':
                    self.inner_rings.append(collection)
                else:
                    self.outer_rings.append(collection)
            logging.debug(f"Anéis abstratos '{ring_type}' desenhados para {len(numbers)} números.")
        except Exception as e:
            logging.error(f"Erro ao desenhar anéis abstratos: {e}")

    def _draw_trajectory(self, current_index, df):
        """
        Desenha trajetórias "flutuantes" para números comuns em concursos consecutivos.
        """
        try:
            history_length = 15
            start_history_index = max(0, current_index - history_length)

            common_numbers_in_history = []
            for i in range(start_history_index, current_index):
                contest1 = df.iloc[i]
                contest2 = df.iloc[i+1]
                numbers1 = set(contest1['Resultado'])
                numbers2 = set(contest2['Resultado'])
                common_numbers = list(numbers1.intersection(numbers2))
                common_numbers_in_history.extend(common_numbers)

                for num in common_numbers:
                    if num in self.number_positions:
                        x1, y1 = self.number_positions[num]
                        num_segments = 40
                        for s in range(num_segments):
                            interp_x = x1 * (s / num_segments) + (MATRIX_COLS / 2) * (1 - (s / num_segments))
                            interp_y = y1 * (s / num_segments) + (MATRIX_ROWS / 2) * (1 - (s / num_segments))
                            interp_x += np.random.normal(0, 0.08)
                            interp_y += np.random.normal(0, 0.08)
                            alpha_segment = (1.0 - (s / num_segments)) * 1.0
                            color_val = s / num_segments
                            seg_color = self.trajectory_cmap(color_val)
                            line, = self.ax.plot([x1, interp_x], [y1, interp_y],
                                                 color=seg_color,
                                                 alpha=alpha_segment,
                                                 linewidth=10.0,
                                                 solid_capstyle='round',
                                                 zorder=0)
                            self.trajectory_lines.append(line)
                            x1, y1 = interp_x, interp_y

            if common_numbers_in_history:
                logging.debug(f"Trajetórias desenhadas para {len(set(common_numbers_in_history))} números comuns no histórico.")
        except Exception as e:
            logging.error(f"Erro ao desenhar trajetórias: {e}")

    def _draw_all_patterns(self, patterns, display_options):
        """
        Desenha todos os padrões (humanos e IA) no canvas.
        """
        try:
            for pattern in patterns:
                is_ai_pattern = pattern.get("user_id") == "AI_Model"

                if is_ai_pattern and not display_options.get('show_ai_patterns', True):
                    continue
                if not is_ai_pattern and not display_options.get('show_human_patterns', True):
                    continue

                mode = pattern.get("mode")
                coordinates = pattern.get("coordinates")
                hypothesis = pattern.get("hypothesis", "")
                confidence = pattern.get("confidence", 3)

                if is_ai_pattern:
                    color = '#FFD700'
                    alpha = 0.2 + (confidence / 5.0) * 0.4
                    linewidth = 3
                    linestyle = '-.'
                    zorder = 6
                    artist_list_target = self.ia_markings_artists
                    prefix = "IA: "
                else:
                    color = 'magenta'
                    alpha = 0.8
                    linewidth = 4
                    linestyle = '--'
                    zorder = 5
                    artist_list_target = self.human_patterns_artists
                    prefix = ""

                artist = None
                if mode == "line" and coordinates and len(coordinates) == 2:
                    x1, y1 = coordinates[0]
                    x2, y2 = coordinates[1]
                    artist, = self.ax.plot([x1, x2], [y1, y2], color=color, alpha=alpha, linewidth=linewidth, linestyle=linestyle, zorder=zorder)
                elif mode == "area" and coordinates and len(coordinates) == 2:
                    x1, y1 = coordinates[0]
                    x2, y2 = coordinates[1]
                    x_min, x_max = min(x1, x2), max(x1, x2)
                    y_min, y_max = min(y1, y2), max(y1, y2)
                    artist = Rectangle((x_min, y_min), x_max - x_min, y_max - y_min, facecolor=color, alpha=alpha, edgecolor='none', zorder=zorder)
                    self.ax.add_patch(artist)
                elif mode == "circle" and coordinates and len(coordinates) == 2:
                    center_x, center_y = coordinates[0]
                    radius = coordinates[1]
                    artist = Circle((center_x, center_y), radius, facecolor=color, alpha=alpha, edgecolor='none', zorder=zorder)
                    self.ax.add_patch(artist)
                elif mode == "free" and coordinates and len(coordinates) > 1:
                    xs = [p[0] for p in coordinates]
                    ys = [p[1] for p in coordinates]
                    artist, = self.ax.plot(xs, ys, color=color, alpha=alpha, linewidth=linewidth, solid_capstyle='round', zorder=zorder)
                
                if artist:
                    artist_list_target.append(artist)
                    if coordinates and len(coordinates) > 0:
                        text_x, text_y = coordinates[0][0], coordinates[0][1] if isinstance(coordinates[0], tuple) else (coordinates[0], coordinates[1])
                        text_artist = self.ax.text(text_x, text_y,
                                     f"{prefix}{hypothesis}",
                                     color='white', fontsize=8, ha='left', va='bottom', 
                                     bbox=dict(facecolor='black', alpha=0.5, edgecolor='none', boxstyle='round,pad=0.3'), 
                                     zorder=zorder+1)
                        self.text_artists.append(text_artist)
        except Exception as e:
            logging.error(f"Erro ao desenhar padrões: {e}")


    def draw_ai_suggestions(self, suggested_patterns):
        """
        Desenha padrões sugeridos pela IA no canvas.
        """
        try:
            for pattern in suggested_patterns:
                mode = pattern.get("mode")
                coordinates = pattern.get("coordinates")
                hypothesis = pattern.get("hypothesis", "Sugestão IA")
                confidence = pattern.get("confidence", 3)

                alpha = 0.2 + (confidence / 5.0) * 0.4
                color = '#FFD700'

                artist = None
                if mode == "line" and coordinates and len(coordinates) == 2:
                    x1, y1 = coordinates[0]
                    x2, y2 = coordinates[1]
                    artist, = self.ax.plot([x1, x2], [y1, y2], color=color, alpha=alpha, linewidth=3, linestyle='-.', zorder=6)
                elif mode == "area" and coordinates and len(coordinates) == 2:
                    x1, y1 = coordinates[0]
                    x2, y2 = coordinates[1]
                    x_min, x_max = min(x1, x2), max(x1, x2)
                    y_min, y_max = min(y1, y2), max(y1, y2)
                    artist = Rectangle((x_min, y_min), x_max - x_min, y_max - y_min, facecolor=color, alpha=alpha, edgecolor='none', zorder=6)
                    self.ax.add_patch(artist)
                elif mode == "circle" and coordinates and len(coordinates) == 2:
                    center_x, center_y = coordinates[0]
                    radius = coordinates[1]
                    artist = Circle((center_x, center_y), radius, facecolor=color, alpha=alpha, edgecolor='none', zorder=6)
                    self.ax.add_patch(artist)
                elif mode == "free" and coordinates and len(coordinates) > 1:
                    xs = [p[0] for p in coordinates]
                    ys = [p[1] for p in coordinates]
                    artist, = self.ax.plot(xs, ys, color=color, alpha=alpha, linewidth=3, solid_capstyle='round', zorder=6)
                
                if artist:
                    self.ia_markings_artists.append(artist)
                    if coordinates and len(coordinates) > 0:
                        text_x, text_y = coordinates[0][0], coordinates[0][1] if isinstance(coordinates[0], tuple) else (coordinates[0], coordinates[1])
                        text_artist = self.ax.text(text_x, text_y,
                                     f"IA: {hypothesis}",
                                     color='white', fontsize=8, ha='left', va='bottom', bbox=dict(facecolor='black', alpha=0.5, edgecolor='none', boxstyle='round,pad=0.3'), zorder=7)
                        self.text_artists.append(text_artist)

            if self.canvas:
                self.canvas.draw_idle()
            logging.info(f"Desenhadas {len(suggested_patterns)} sugestões da IA.")
        except Exception as e:
            logging.error(f"Erro ao desenhar sugestões da IA: {e}")

    def _get_number_grid_coords(self, number):
        """
        Retorna as coordenadas (coluna, linha) de um número na matriz 6x10.
        """
        if 1 <= number <= TOTAL_NUMBERS:
            col_idx = (number - 1) % MATRIX_COLS
            row_idx = (number - 1) // MATRIX_COLS
            return (float(col_idx), float(row_idx))
        return None