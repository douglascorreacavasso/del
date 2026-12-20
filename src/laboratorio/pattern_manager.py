# pattern_manager.py

import logging
import numpy as np
import tkinter as tk
from tkinter import simpledialog, messagebox
from drawing_tools import DrawingTools # Importa o DrawingTools
import sqlite3 # Para persistência SQLite
import json # Para serializar/deserializar coordenadas e tags
import uuid # Para IDs únicos
import datetime # Para timestamps
import os # Para verificar a existência do arquivo do banco de dados

# Configuração de Logging para este módulo
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s: %(message)s')

# --- Constantes do Banco de Dados ---
DB_NAME = "patterns.db"
TABLE_NAME = "patterns"

class PatternManager:
    """
    Gerencia a interação do usuário para criar e editar padrões abstratos
    no canvas de animação, incluindo a associação de metadados como hipóteses,
    tags e nível de confiança, e a persistência desses padrões.
    """
    def __init__(self, ax, canvas=None): # canvas pode ser None inicialmente
        """
        Inicializa o PatternManager.
        Args:
            ax: O objeto Axes do Matplotlib.
            canvas: O objeto FigureCanvasTkAgg do Matplotlib.
                    Pode ser None inicialmente e definido depois com set_canvas.
        """
        self.ax = ax
        self.canvas = canvas
        self.drawing_tools = DrawingTools(ax, canvas) # Passa canvas para DrawingTools
        self.marking_mode = "none" # "none", "line", "area", "circle", "free"
        self.is_drawing = False
        self.start_coords = None # Coordenadas de início do arrasto
        self.freehand_coords = [] # Para o modo de desenho livre

        # Estrutura para o padrão temporário em progresso
        self.current_pattern_data = {
            "id": None, # ID único para o padrão
            "mode": "none",
            "coordinates": None, # Agora None, será uma lista de tuplas/listas
            "hypothesis": "",
            "tags": [],
            "confidence": 3, # Nível de confiança de 1 a 5
            "contest_num": None, # Número do concurso ao qual o padrão se refere
            "timestamp": None, # Quando foi criado/modificado
            "user_id": "default_user", # ID do usuário que criou o padrão
            "ai_feedback": None # NOVO: Para armazenar feedback da IA (like/dislike)
        }
        
        # Inicializa o banco de dados primeiro
        self._init_db()
        # Conecta os eventos do Matplotlib (após o canvas estar pronto e o DB inicializado)
        self._connect_mpl_events()
        logging.info("📝 PatternManager inicializado.")

    def set_canvas(self, canvas):
        """Atualiza a referência do canvas. Usado após recriação do canvas."""
        self.canvas = canvas
        self.drawing_tools.set_canvas(canvas) # Atualiza também no DrawingTools
        self._connect_mpl_events() # Reconecta os eventos se o canvas for recriado

    def _init_db(self):
        """Inicializa o banco de dados SQLite e cria a tabela se não existir."""
        try:
            self.conn = sqlite3.connect(DB_NAME)
            self.cursor = self.conn.cursor()
            self._create_table()
            logging.info(f"Banco de dados SQLite '{DB_NAME}' inicializado.")
        except sqlite3.Error as e:
            logging.error(f"❌ Erro ao inicializar o banco de dados SQLite: {e}")
            messagebox.showerror("Erro de Banco de Dados", f"Não foi possível conectar ou inicializar o banco de dados de padrões: {e}")

    def _create_table(self):
        """
        Cria a tabela de padrões se ela não existir e adiciona colunas ausentes.
        Isso garante a compatibilidade com versões anteriores do banco de dados.
        """
        try:
            # Tenta criar a tabela com todas as colunas esperadas.
            # PRIMARY KEY id, TEXT NOT NULL mode são cruciais.
            self.cursor.execute(f'''
                CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
                    id TEXT PRIMARY KEY,
                    mode TEXT NOT NULL DEFAULT 'none', -- Definindo um DEFAULT para 'mode'
                    coordinates TEXT,
                    hypothesis TEXT,
                    tags TEXT,
                    confidence INTEGER,
                    contest_num INTEGER,
                    timestamp TEXT,
                    user_id TEXT,
                    ai_feedback TEXT DEFAULT NULL
                )
            ''')
            self.conn.commit()
            logging.info(f"Tabela '{TABLE_NAME}' verificada/criada no banco de dados.")

            # Lista de colunas esperadas e seus tipos, incluindo o DEFAULT para 'mode'
            expected_columns = {
                'mode': 'TEXT NOT NULL DEFAULT \'none\'',
                'coordinates': 'TEXT',
                'hypothesis': 'TEXT',
                'tags': 'TEXT',
                'confidence': 'INTEGER',
                'contest_num': 'INTEGER',
                'timestamp': 'TEXT',
                'user_id': 'TEXT',
                'ai_feedback': 'TEXT DEFAULT NULL'
            }

            # Obtém as colunas existentes na tabela
            self.cursor.execute(f"PRAGMA table_info({TABLE_NAME});")
            existing_columns = {info[1] for info in self.cursor.fetchall()}

            # Adiciona colunas que podem estar faltando
            for col_name, col_type_def in expected_columns.items():
                if col_name not in existing_columns:
                    try:
                        # Adiciona a coluna. Para NOT NULL, SQLite permite adicionar se DEFAULT for fornecido.
                        self.cursor.execute(f"ALTER TABLE {TABLE_NAME} ADD COLUMN {col_name} {col_type_def};")
                        self.conn.commit()
                        logging.info(f"Coluna '{col_name}' adicionada à tabela '{TABLE_NAME}'.")
                    except sqlite3.Error as add_col_e:
                        logging.error(f"❌ Erro ao adicionar coluna '{col_name}' à tabela: {add_col_e}")
                        # Se falhar ao adicionar NOT NULL, tente adicionar como NULLABLE e depois atualizar
                        if 'NOT NULL' in col_type_def:
                            try:
                                self.cursor.execute(f"ALTER TABLE {TABLE_NAME} ADD COLUMN {col_name} {col_type_def.replace('NOT NULL', 'NULL')};")
                                self.cursor.execute(f"UPDATE {TABLE_NAME} SET {col_name} = 'none' WHERE {col_name} IS NULL;") # Exemplo para 'mode'
                                self.conn.commit()
                                logging.info(f"Coluna '{col_name}' adicionada como NULLABLE e preenchida com default.")
                            except Exception as fallback_e:
                                logging.error(f"❌ Erro no fallback ao adicionar coluna '{col_name}': {fallback_e}")
            self.conn.commit() # Garante que todas as alterações sejam salvas
        except sqlite3.Error as e:
            logging.error(f"❌ Erro ao criar/verificar a tabela no banco de dados SQLite: {e}")
            messagebox.showerror("Erro de Banco de Dados", f"Não foi possível criar ou verificar a tabela de padrões: {e}")
        except Exception as e:
            logging.error(f"❌ Erro inesperado em _create_table: {e}")
            messagebox.showerror("Erro", f"Ocorreu um erro inesperado ao configurar o banco de dados: {e}")


    def _connect_mpl_events(self):
        """Conecta os eventos do Matplotlib para interação do usuário."""
        if self.canvas:
            # Desconecta eventos anteriores para evitar duplicação
            if hasattr(self, 'cid_press') and self.cid_press:
                self.canvas.mpl_disconnect(self.cid_press)
                self.canvas.mpl_disconnect(self.cid_motion)
                self.canvas.mpl_disconnect(self.cid_release)
                logging.debug("Eventos MPL desconectados para reconexão.")

            self.cid_press = self.canvas.mpl_connect('button_press_event', self._on_button_press)
            self.cid_motion = self.canvas.mpl_connect('motion_notify_event', self._on_mouse_motion)
            self.cid_release = self.canvas.mpl_connect('button_release_event', self._on_button_release)
            logging.debug("Eventos MPL conectados.")
        else:
            logging.warning("Canvas não definido. Não foi possível conectar eventos MPL.")

    def set_marking_mode(self, mode):
        """Define o modo de marcação atual."""
        self.marking_mode = mode
        self.is_drawing = False
        self.start_coords = None
        self.freehand_coords = []
        self.drawing_tools._clear_temp_artists() # Limpa qualquer desenho temporário anterior
        if self.canvas: # Garante que o canvas exista antes de desenhar
            self.canvas.draw_idle() # Redesenha o canvas para refletir a limpeza

        # Altera o cursor do mouse com base no modo
        if self.canvas: # Garante que o canvas exista antes de configurar o cursor
            if mode in ["line", "area", "circle", "free"]:
                self.canvas.get_tk_widget().config(cursor="crosshair")
            else:
                self.canvas.get_tk_widget().config(cursor="") # Volta ao cursor padrão

        logging.info(f"Modo de marcação definido para: {self.marking_mode}")
        self.current_pattern_data["mode"] = mode # Atualiza o modo no dado do padrão

    def _on_button_press(self, event):
        """Lida com o evento de pressionar o botão do mouse no canvas."""
        if event.inaxes == self.ax:
            if self.marking_mode != "none":
                self.is_drawing = True
                self.start_coords = (event.xdata, event.ydata)
                self.freehand_coords = [(event.xdata, event.ydata)]
                logging.debug(f"Início do desenho em ({event.xdata:.2f}, {event.ydata:.2f}) no modo {self.marking_mode}.")

    def _on_mouse_motion(self, event):
        """Lida com o evento de movimento do mouse enquanto arrasta no canvas."""
        if not self.is_drawing or event.inaxes != self.ax:
            return

        current_x, current_y = event.xdata, event.ydata
        
        # Limpa os desenhos temporários do frame anterior
        self.drawing_tools._clear_temp_artists()

        if self.marking_mode == "line":
            if self.start_coords:
                self.drawing_tools.draw_abstract_line(self.start_coords, (current_x, current_y))
        elif self.marking_mode == "area":
            if self.start_coords:
                self.drawing_tools.draw_abstract_area(self.start_coords, (current_x, current_y))
        elif self.marking_mode == "circle":
            if self.start_coords:
                # Calcula o raio com base na distância do ponto inicial ao atual
                radius = np.sqrt((current_x - self.start_coords[0])**2 +
                                 (current_y - self.start_coords[1])**2)
                self.drawing_tools.draw_abstract_circle(self.start_coords, radius)
        elif self.marking_mode == "free":
            self.freehand_coords.append((current_x, current_y))
            self.drawing_tools.draw_abstract_freehand(self.freehand_coords)
        
        if self.canvas:
            self.canvas.draw_idle() # Redesenha apenas as áreas que mudaram

    def _on_button_release(self, event):
        """Lida com o evento de soltar o botão do mouse no canvas."""
        if not self.is_drawing:
            return

        self.is_drawing = False
        end_x, end_y = event.xdata, event.ydata
        logging.debug(f"Mouse liberado em {end_x:.2f}, {end_y:.2f} no modo {self.marking_mode}")

        # Finaliza o desenho e armazena as coordenadas no current_pattern_data
        if self.marking_mode == "line":
            self.current_pattern_data["coordinates"] = [self.start_coords, (end_x, end_y)]
            logging.info(f"Padrão de Linha finalizado: {self.current_pattern_data['coordinates']}")
        elif self.marking_mode == "area":
            self.current_pattern_data["coordinates"] = [self.start_coords, (end_x, end_y)]
            logging.info(f"Padrão de Área finalizado: {self.current_pattern_data['coordinates']}")
        elif self.marking_mode == "circle":
            radius = np.sqrt((end_x - self.start_coords[0])**2 +
                             (end_y - self.start_coords[1])**2)
            self.current_pattern_data["coordinates"] = [(self.start_coords[0], self.start_coords[1]), radius] # Centro e Raio
            logging.info(f"Padrão de Círculo finalizado: {self.current_pattern_data['coordinates']}")
        elif self.marking_mode == "free":
            if len(self.freehand_coords) > 1:
                self.current_pattern_data["coordinates"] = self.freehand_coords
                logging.info(f"Padrão Livre finalizado com {len(self.freehand_coords)} pontos.")
            else:
                logging.warning("Padrão livre com poucos pontos, ignorado.")
                self.current_pattern_data["mode"] = "none"
                self.current_pattern_data["coordinates"] = None
        
        self.start_coords = None
        self.freehand_coords = []
        
        if self.current_pattern_data["mode"] != "none" and self.current_pattern_data["coordinates"] is not None:
            # Desenha o padrão capturado como um "padrão ativo" para o usuário ver
            # A cor magenta indica que é um padrão recém-criado/ativo
            self.drawing_tools.draw_pattern(self.current_pattern_data, color='magenta', alpha=0.8, linewidth=4, zorder=5)
            if self.canvas:
                self.canvas.draw_idle()

    def insert_hypothesis_ui(self, master):
        """
        Abre uma caixa de diálogo para o usuário inserir uma hipótese
        para o padrão atual.
        """
        try:
            if self.current_pattern_data["coordinates"] is None and self.current_pattern_data["mode"] == "none":
                logging.warning("Nenhum padrão ativo para adicionar hipótese.")
                messagebox.showinfo("Aviso", "Por favor, crie ou selecione um padrão primeiro para inserir uma hipótese.")
                return

            dialog_title = "Inserir Hipótese Abstrata"
            prompt = "Descreva sua hipótese para este padrão (ex: 'Números tendem a agrupar no centro'):"
            initial_value = self.current_pattern_data["hypothesis"]

            hypothesis = simpledialog.askstring(dialog_title, prompt, parent=master, initialvalue=initial_value)

            if hypothesis is not None: # Se o usuário não cancelou
                self.current_pattern_data["hypothesis"] = hypothesis
                logging.info(f"Hipótese adicionada: '{hypothesis}' ao padrão de modo '{self.current_pattern_data['mode']}'")
            else:
                logging.info("Inserção de hipótese cancelada.")
        except Exception as e:
            logging.error(f"❌ Erro em PatternManager.insert_hypothesis_ui: {e}")

    def add_tags_ui(self, master):
        """
        Abre uma caixa de diálogo para o usuário adicionar tags abstratas
        ao padrão atual.
        """
        try:
            # Verifica se há um padrão sendo trabalhado
            if self.current_pattern_data["coordinates"] is None and self.current_pattern_data["mode"] == "none":
                logging.warning("Nenhum padrão ativo para adicionar tags.")
                messagebox.showinfo("Aviso", "Por favor, crie ou selecione um padrão primeiro para adicionar tags.")
                return

            dialog_title = "Adicionar Tags Abstratas"
            prompt = "Insira tags separadas por vírgula (ex: 'energia, fluxo, sorte'):"
            initial_value = ", ".join(self.current_pattern_data["tags"])

            tags_string = simpledialog.askstring(dialog_title, prompt, parent=master, initialvalue=initial_value)

            if tags_string is not None: # Se o usuário não cancelou
                processed_tags = [tag.strip().lower() for tag in tags_string.split(',') if tag.strip()]
                # Adiciona apenas tags novas e garante unicidade
                for tag in processed_tags:
                    if tag not in self.current_pattern_data["tags"]:
                        self.current_pattern_data["tags"].append(tag)
                self.current_pattern_data["tags"].sort() # Garante ordem
                logging.info(f"Tags adicionadas: {self.current_pattern_data['tags']} ao padrão de modo '{self.current_pattern_data['mode']}'")
            else:
                logging.info("Adição de tags cancelada.")
        except Exception as e:
            logging.error(f"❌ Erro em PatternManager.add_tags_ui: {e}")

    def set_current_confidence(self, level):
        """Define o nível de confiança para o padrão atual."""
        if 1 <= level <= 5:
            self.current_pattern_data["confidence"] = level
            logging.info(f"Nível de confiança definido para: {level}")
        else:
            logging.warning(f"Nível de confiança inválido: {level}. Deve ser entre 1 e 5.")

    def save_current_pattern(self, contest_num):
        """
        Salva o padrão atualmente em progresso no banco de dados.
        Gera um novo ID se for um novo padrão.
        """
        if self.current_pattern_data["mode"] == "none" or self.current_pattern_data["coordinates"] is None:
            logging.warning("Nenhum padrão ativo para salvar.")
            return False

        try:
            # Se não houver ID, é um novo padrão
            if self.current_pattern_data["id"] is None:
                self.current_pattern_data["id"] = uuid.uuid4().hex
                self.current_pattern_data["timestamp"] = datetime.datetime.now().isoformat()
                self.current_pattern_data["contest_num"] = contest_num # Associa ao concurso atual
                
                self.cursor.execute(f'''
                    INSERT INTO {TABLE_NAME} (id, mode, coordinates, hypothesis, tags, confidence, contest_num, timestamp, user_id, ai_feedback)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    self.current_pattern_data["id"],
                    self.current_pattern_data["mode"],
                    json.dumps(self.current_pattern_data["coordinates"]), # Serializa coordenadas
                    self.current_pattern_data["hypothesis"],
                    json.dumps(self.current_pattern_data["tags"]), # Serializa tags
                    self.current_pattern_data["confidence"],
                    self.current_pattern_data["contest_num"],
                    self.current_pattern_data["timestamp"],
                    self.current_pattern_data["user_id"],
                    self.current_pattern_data["ai_feedback"]
                ))
                logging.info(f"Novo padrão salvo: ID {self.current_pattern_data['id'][:8]}..., Modo: {self.current_pattern_data['mode']}")
            else:
                # Se já tem ID, é uma atualização
                self.cursor.execute(f'''
                    UPDATE {TABLE_NAME}
                    SET mode = ?, coordinates = ?, hypothesis = ?, tags = ?, confidence = ?, contest_num = ?, timestamp = ?, user_id = ?, ai_feedback = ?
                    WHERE id = ?
                ''', (
                    self.current_pattern_data["mode"],
                    json.dumps(self.current_pattern_data["coordinates"]),
                    self.current_pattern_data["hypothesis"],
                    json.dumps(self.current_pattern_data["tags"]),
                    self.current_pattern_data["confidence"],
                    contest_num, # Atualiza o concurso também
                    datetime.datetime.now().isoformat(), # Atualiza o timestamp de modificação
                    self.current_pattern_data["user_id"],
                    self.current_pattern_data["ai_feedback"],
                    self.current_pattern_data["id"]
                ))
                logging.info(f"Padrão atualizado: ID {self.current_pattern_data['id'][:8]}..., Modo: {self.current_pattern_data['mode']}")

            self.conn.commit()
            self.clear_current_pattern_data() # Limpa o padrão atual após salvar
            self.set_marking_mode("none") # Volta para o modo "nenhum"
            return True
        except sqlite3.Error as e:
            logging.error(f"❌ Erro ao salvar/atualizar padrão no banco de dados SQLite: {e}")
            messagebox.showerror("Erro de Banco de Dados", f"Não foi possível salvar o padrão: {e}")
            return False
        except Exception as e:
            logging.error(f"❌ Erro inesperado ao salvar padrão: {e}")
            messagebox.showerror("Erro", f"Ocorreu um erro inesperado ao salvar o padrão: {e}")
            return False

    def load_patterns_from_db(self, file_path=None):
        """
        Carrega todos os padrões do banco de dados.
        Se file_path for fornecido, tenta importar padrões desse arquivo.
        """
        db_path = file_path if file_path else DB_NAME
        patterns = []
        try:
            conn_load = sqlite3.connect(db_path)
            cursor_load = conn_load.cursor()

            # Get existing columns to handle schema evolution gracefully
            cursor_load.execute(f"PRAGMA table_info({TABLE_NAME});")
            existing_columns_info = cursor_load.fetchall()
            existing_column_names = {info[1] for info in existing_columns_info}

            # Construct the SELECT query dynamically based on existing columns
            # Ensure 'mode' is always selected, even if it might be missing in old DBs (handled by default value below)
            columns_to_select = [
                "id", "mode", "coordinates", "hypothesis", "tags", 
                "confidence", "contest_num", "timestamp", "user_id"
            ]
            if 'ai_feedback' in existing_column_names:
                columns_to_select.append('ai_feedback')
            
            select_query = f"SELECT {', '.join(columns_to_select)} FROM {TABLE_NAME}"
            cursor_load.execute(select_query)
            rows = cursor_load.fetchall()

            for row in rows:
                # Map row data to pattern dictionary based on column existence
                pattern = {
                    "id": row[columns_to_select.index("id")],
                    "mode": row[columns_to_select.index("mode")] if "mode" in existing_column_names else 'none', # Default if missing
                    "coordinates": json.loads(row[columns_to_select.index("coordinates")]) if row[columns_to_select.index("coordinates")] else None,
                    "hypothesis": row[columns_to_select.index("hypothesis")],
                    "tags": json.loads(row[columns_to_select.index("tags")]) if row[columns_to_select.index("tags")] else [],
                    "confidence": row[columns_to_select.index("confidence")],
                    "contest_num": row[columns_to_select.index("contest_num")],
                    "timestamp": row[columns_to_select.index("timestamp")],
                    "user_id": row[columns_to_select.index("user_id")]
                }
                # Assign ai_feedback based on its presence in the row tuple
                if 'ai_feedback' in existing_column_names:
                    pattern["ai_feedback"] = row[columns_to_select.index("ai_feedback")]
                else:
                    pattern["ai_feedback"] = None

                patterns.append(pattern)
            conn_load.close()
            logging.info(f"Carregados {len(patterns)} padrões do banco de dados '{db_path}'.")
            return patterns
        except sqlite3.Error as e:
            logging.error(f"❌ Erro no banco de dados SQLite ao carregar padrões: {e}")
            messagebox.showerror("Erro de Banco de Dados", f"Não foi possível carregar padrões do banco de dados: {e}")
            return []
        except json.JSONDecodeError as e:
            logging.error(f"❌ Erro de decodificação JSON ao carregar padrões: {e}. Dados corrompidos?")
            messagebox.showerror("Erro de Dados", f"Erro ao ler dados de padrões (JSON corrompido?): {e}")
            return []
        except Exception as e:
            logging.error(f"❌ Erro inesperado ao carregar padrões: {e}")
            messagebox.showerror("Erro", f"Ocorreu um erro inesperado ao carregar padrões: {e}")
            return []

    def get_pattern_by_id(self, pattern_id):
        """Retorna um padrão específico pelo seu ID."""
        try:
            # Garante que todas as colunas sejam selecionadas para evitar erros de índice
            self.cursor.execute(f"SELECT id, mode, coordinates, hypothesis, tags, confidence, contest_num, timestamp, user_id, ai_feedback FROM {TABLE_NAME} WHERE id = ?", (pattern_id,))
            row = self.cursor.fetchone()
            if row:
                pattern = {
                    "id": row[0],
                    "mode": row[1],
                    "coordinates": json.loads(row[2]) if row[2] else None,
                    "hypothesis": row[3],
                    "tags": json.loads(row[4]) if row[4] else [],
                    "confidence": row[5],
                    "contest_num": row[6],
                    "timestamp": row[7],
                    "user_id": row[8],
                    "ai_feedback": row[9]
                }
                return pattern
            return None
        except sqlite3.Error as e:
            logging.error(f"❌ Erro ao buscar padrão por ID no banco de dados SQLite: {e}")
            return None
        except json.JSONDecodeError as e:
            logging.error(f"❌ Erro de decodificação JSON ao buscar padrão por ID: {e}")
            return None
        except Exception as e:
            logging.error(f"❌ Erro inesperado ao buscar padrão por ID: {e}")
            return None

    def update_pattern(self, pattern_id, new_hypothesis, new_tags, new_confidence):
        """Atualiza os metadados de um padrão existente."""
        try:
            self.cursor.execute(f'''
                UPDATE {TABLE_NAME}
                SET hypothesis = ?, tags = ?, confidence = ?, timestamp = ?
                WHERE id = ?
            ''', (
                new_hypothesis,
                json.dumps(new_tags),
                new_confidence,
                datetime.datetime.now().isoformat(),
                pattern_id
            ))
            self.conn.commit()
            logging.info(f"Padrão ID {pattern_id[:8]}... atualizado.")
            return True
        except sqlite3.Error as e:
            logging.error(f"❌ Erro ao atualizar padrão no banco de dados SQLite: {e}")
            messagebox.showerror("Erro de Banco de Dados", f"Não foi possível atualizar o padrão: {e}")
            return False
        except Exception as e:
            logging.error(f"❌ Erro inesperado ao atualizar padrão: {e}")
            messagebox.showerror("Erro", f"Ocorreu um erro inesperado ao atualizar o padrão: {e}")
            return False

    def delete_pattern(self, pattern_id):
        """Remove um padrão do banco de dados."""
        try:
            self.cursor.execute(f"DELETE FROM {TABLE_NAME} WHERE id = ?", (pattern_id,))
            self.conn.commit()
            logging.info(f"Padrão ID {pattern_id[:8]}... removido do banco de dados.")
            return True
        except sqlite3.Error as e:
            logging.error(f"❌ Erro ao deletar padrão no banco de dados SQLite: {e}")
            messagebox.showerror("Erro de Banco de Dados", f"Não foi possível remover o padrão: {e}")
            return False
        except Exception as e:
            logging.error(f"❌ Erro inesperado ao deletar padrão: {e}")
            messagebox.showerror("Erro", f"Ocorreu um erro inesperado ao deletar o padrão: {e}")
            return False

    def clear_current_pattern_data(self):
        """Limpa os dados do padrão atualmente em progresso."""
        self.current_pattern_data = {
            "id": None,
            "mode": "none",
            "coordinates": None,
            "hypothesis": "",
            "tags": [],
            "confidence": 3,
            "contest_num": None,
            "timestamp": None,
            "user_id": "default_user",
            "ai_feedback": None
        }
        logging.debug("Dados do padrão atual limpos.")

    def get_current_pattern_data(self):
        """Retorna os dados do padrão atualmente em progresso."""
        return self.current_pattern_data

    def __del__(self):
        """Fecha a conexão com o banco de dados ao destruir o objeto."""
        if hasattr(self, 'conn') and self.conn:
            self.conn.close()
            logging.info("Conexão com o banco de dados SQLite fechada.")

    def view_saved_patterns_ui(self, master, df):
        """
        Abre uma nova janela para visualizar e gerenciar padrões salvos.
        Esta é uma função de placeholder, a implementação real estaria aqui.
        """
        messagebox.showinfo("Funcionalidade em Desenvolvimento", "A funcionalidade de 'Ver Padrões Salvos' será implementada em breve!")
        logging.info("Solicitação de visualização de padrões salvos.")

    def draw_pattern(self, pattern_data, color='magenta', alpha=0.8, linewidth=4, zorder=5):
        """
        Desenha um padrão usando DrawingTools. Este método é um wrapper para DrawingTools.
        É chamado quando um padrão ativo precisa ser visualizado.
        """
        logging.debug(f"PatternManager.draw_pattern chamado para modo: {pattern_data.get('mode')}")
        mode = pattern_data.get("mode")
        coordinates = pattern_data.get("coordinates")

        if not coordinates:
            logging.warning(f"Padrão com modo '{mode}' não possui coordenadas para desenho.")
            return

        # Delega o desenho para DrawingTools
        if mode == "line" and len(coordinates) == 2:
            self.drawing_tools.draw_abstract_line(coordinates[0], coordinates[1], color=color, alpha=alpha, linewidth=linewidth, zorder=zorder)
        elif mode == "area" and len(coordinates) == 2:
            self.drawing_tools.draw_abstract_area(coordinates[0], coordinates[1], color=color, alpha=alpha, zorder=zorder)
        elif mode == "circle" and len(coordinates) == 2: # (center_coords, radius)
            self.drawing_tools.draw_abstract_circle(coordinates[0], coordinates[1], color=color, alpha=alpha, zorder=zorder)
        elif mode == "free" and len(coordinates) > 1:
            self.drawing_tools.draw_abstract_freehand(coordinates, color=color, alpha=alpha, linewidth=linewidth, zorder=zorder)
        else:
            logging.warning(f"Modo de padrão '{mode}' ou formato de coordenadas inválido para desenho.")

