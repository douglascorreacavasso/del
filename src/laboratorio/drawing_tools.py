# drawing_tools.py

import matplotlib.pyplot as plt
import numpy as np
import logging
from matplotlib.patches import Polygon, Circle, Rectangle
from matplotlib.lines import Line2D

# Configuração de Logging para este módulo
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s: %(message)s')

class DrawingTools:
    """
    Fornece métodos para desenhar formas abstratas e psicodélicas
    no canvas do Matplotlib, interpretando marcações do usuário.
    """
    def __init__(self, ax, canvas=None): # Agora aceita canvas
        self.ax = ax
        self.canvas = canvas # Atributo para o canvas
        self.temp_artists = [] # Lista para armazenar artistas temporários para limpeza

    def set_canvas(self, canvas):
        """Atualiza a referência do canvas. Usado após recriação do canvas."""
        self.canvas = canvas

    def _clear_temp_artists(self):
        """Remove todos os artistas temporários do canvas."""
        try:
            for artist in self.temp_artists:
                try:
                    artist.remove()
                except ValueError:
                    # Pode ocorrer se o artista já foi removido por alguma outra razão
                    pass
            self.temp_artists = []
            if self.canvas:
                self.canvas.draw_idle() # Redesenha para remover os artistas
        except Exception as e:
            logging.error(f"❌ Erro em DrawingTools._clear_temp_artists: {e}")

    def _add_temp_artist(self, artist):
        """Adiciona um artista à lista de artistas temporários."""
        self.temp_artists.append(artist)

    def display_to_data_coords(self, display_x, display_y):
        """
        Converte coordenadas de pixel da tela (display) para coordenadas de dados do gráfico.
        Args:
            display_x (float): Coordenada X em pixels na tela.
            display_y (float): Coordenada Y em pixels na tela.
        Returns:
            tuple: Coordenadas (x, y) no sistema de dados do Matplotlib.
        """
        if self.ax and self.canvas:
            # Transforma as coordenadas de display para coordenadas de figura
            fig_coords = self.canvas.figure.transFigure.inverted().transform((display_x, display_y))
            # Transforma as coordenadas de figura para coordenadas de dados do eixo
            data_coords = self.ax.transData.inverted().transform(fig_coords)
            return data_coords
        logging.warning("Canvas ou Axes não configurados para conversão de coordenadas de display para data.")
        return None

    def data_to_display_coords(self, data_x, data_y):
        """
        Converte coordenadas de dados do gráfico para coordenadas de pixel da tela (display).
        Args:
            data_x (float): Coordenada X no sistema de dados do Matplotlib.
            data_y (float): Coordenada Y no sistema de dados do Matplotlib.
        Returns:
            tuple: Coordenadas (x, y) em pixels na tela.
        """
        if self.ax and self.canvas:
            # Transforma as coordenadas de dados do eixo para coordenadas de figura
            fig_coords = self.ax.transData.transform((data_x, data_y))
            # Transforma as coordenadas de figura para coordenadas de display
            display_coords = self.canvas.figure.transFigure.transform(fig_coords)
            return display_coords
        logging.warning("Canvas ou Axes não configurados para conversão de coordenadas de data para display.")
        return None

    def draw_abstract_line(self, start_coords, end_coords, color='red', alpha=0.7, linewidth=2):
        """
        Desenha uma "linha abstrata" como um rastro de partículas luminosas ou feixe de energia.
        Args:
            start_coords (tuple): Coordenadas (x, y) de início na matriz.
            end_coords (tuple): Coordenadas (x, y) de fim na matriz.
            color (str): Cor base da linha.
            alpha (float): Transparência da linha.
            linewidth (int): Largura percebida do rastro.
        """
        try:
            self._clear_temp_artists() # Limpa o desenho anterior antes de desenhar o novo
            
            x1, y1 = start_coords
            x2, y2 = end_coords

            line_artist, = self.ax.plot([x1, x2], [y1, y2], color=color, alpha=alpha, linewidth=linewidth, solid_capstyle='round', zorder=4)
            self._add_temp_artist(line_artist)
            if self.canvas:
                self.canvas.draw_idle()
            logging.debug(f"Desenhando linha abstrata de {start_coords} para {end_coords}")
            return line_artist # Retorna o artista para que possa ser removido ou atualizado
        except Exception as e:
            logging.error(f"❌ Erro em DrawingTools.draw_abstract_line: {e}")
            return None

    def draw_abstract_area(self, start_coords, end_coords, color='blue', alpha=0.3):
        """
        Desenha uma "área abstrata" como uma zona de cor translúcida e vibrante.
        Args:
            start_coords (tuple): Coordenadas (x, y) do canto superior esquerdo na matriz.
            end_coords (tuple): Coordenadas (x, y) do canto inferior direito na matriz.
            color (str): Cor base da área.
            alpha (float): Transparência da área.
        """
        try:
            self._clear_temp_artists()
            
            x1, y1 = start_coords
            x2, y2 = end_coords

            # Garante que as coordenadas sejam min/max para formar um retângulo válido
            x_min, x_max = min(x1, x2), max(x1, x2)
            y_min, y_max = min(y1, y2), max(y1, y2)

            rect = Rectangle((x_min, y_min), x_max - x_min, y_max - y_min,
                             facecolor=color, alpha=alpha, zorder=4, edgecolor='none')
            self.ax.add_patch(rect)
            self._add_temp_artist(rect)
            if self.canvas:
                self.canvas.draw_idle()
            logging.debug(f"Desenhando área abstrata de {start_coords} para {end_coords}")
            return rect
        except Exception as e:
            logging.error(f"❌ Erro em DrawingTools.draw_abstract_area: {e}")
            return None

    def draw_abstract_circle(self, center_coords, radius, color='green', alpha=0.4):
        """
        Desenha um "círculo abstrato" como um halo de luz pulsante ou vórtice de cor.
        Args:
            center_coords (tuple): Coordenadas (x, y) do centro na matriz.
            radius (float): Raio do círculo.
            color (str): Cor base do círculo.
            alpha (float): Transparência do círculo.
        """
        try:
            self._clear_temp_artists()
            
            x_c, y_c = center_coords
            
            circle = Circle((x_c, y_c), radius, facecolor=color, alpha=alpha, zorder=4, edgecolor='none')
            self.ax.add_patch(circle)
            self._add_temp_artist(circle)
            if self.canvas:
                self.canvas.draw_idle()
            logging.debug(f"Desenhando círculo abstrato em {center_coords} com raio {radius}")
            return circle
        except Exception as e:
            logging.error(f"❌ Erro em DrawingTools.draw_abstract_circle: {e}")
            return None

    def draw_abstract_freehand(self, path_coords, color='purple', alpha=0.5, linewidth=3):
        """
        Cria um "desenho livre abstrato" como um fluxo orgânico de cor ou nuvem de partículas.
        Args:
            path_coords (list): Lista de tuplas (x, y) que formam o caminho.
            color (str): Cor base do fluxo.
            alpha (float): Transparência do fluxo.
            linewidth (int): Largura percebida do fluxo.
        """
        try:
            self._clear_temp_artists()
            
            if not path_coords or len(path_coords) < 2:
                logging.warning("DrawingTools.draw_abstract_freehand: Coordenadas insuficientes para desenhar.")
                return None

            xs = [p[0] for p in path_coords]
            ys = [p[1] for p in path_coords]

            line_artist, = self.ax.plot(xs, ys, color=color, alpha=alpha, linewidth=linewidth, solid_capstyle='round', zorder=4)
            self._add_temp_artist(line_artist)
            if self.canvas:
                self.canvas.draw_idle()
            logging.debug(f"Desenhando traço livre abstrato com {len(path_coords)} pontos.")
            return line_artist # Retorna o artista principal
        except Exception as e:
            logging.error(f"❌ Erro em DrawingTools.draw_abstract_freehand: {e}")
            return None

