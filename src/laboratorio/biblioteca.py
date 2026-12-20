# biblioteca.py

import subprocess
import sys
import importlib.util
import logging
import os
import tkinter as tk
from tkinter import ttk, messagebox
import threading
import time # Usado para simular um pequeno atraso e visualizar a animação

# --- Configuração de Logging ---
# Configura o logging para que as mensagens também apareçam no console, além de serem usadas na splash screen
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s: %(message)s')

# --- Lista de Bibliotecas a Serem Verificadas/Instaladas ---
# Formato: (nome_para_pip_install, nome_para_import)
# Use o nome do módulo como ele aparece no import (ex: 'bs4' para 'beautifulsoup4')
REQUIRED_LIBRARIES = [
    ("pandas", "pandas"),
    ("numpy", "numpy"),
    ("requests", "requests"),
    ("beautifulsoup4", "bs4"),
    ("scikit-learn", "sklearn"),
    ("holidays", "holidays"),
    ("pyephem", "ephem"),
    ("skyfield", "skyfield"),
    ("pytz", "pytz"),
    ("matplotlib", "matplotlib"),
    ("seaborn", "seaborn"),
    ("ta", "ta"),
    ("tensorflow", "tensorflow"),
    ("joblib", "joblib"),
    ("scipy", "scipy"),
    ("statsmodels", "statsmodels"),
    ("networkx", "networkx"),
    ("ruptures", "ruptures"),
    ("nolds", "nolds"),
]

class SplashScreen(tk.Toplevel):
    """
    Cria uma tela de carregamento (splash screen) personalizada.
    """
    def __init__(self, parent):
        super().__init__(parent)
        self.parent = parent
        self.title("Carregando...")
        self.geometry("450x250") # Tamanho da janela
        self.resizable(False, False) # Impede redimensionamento
        self.overrideredirect(True) # Remove a barra de título e bordas para um visual mais limpo

        # Centraliza a janela na tela
        self.update_idletasks()
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()
        x = (screen_width // 2) - (self.winfo_width() // 2)
        y = (screen_height // 2) - (self.winfo_height() // 2)
        self.geometry(f"+{x}+{y}")

        # Estilo "bonitinho e clássico"
        self.configure(bg="#f0f0f0") # Fundo cinza claro
        
        # Frame para conter os elementos e dar um padding visual
        main_frame = tk.Frame(self, bg="#f0f0f0", bd=5, relief="ridge") # Borda em relevo
        main_frame.pack(expand=True, fill="both", padx=20, pady=20)

        # Título principal
        self.title_label = ttk.Label(main_frame, text="Iniciando Mega Sena AI...", 
                                     font=("Inter", 18, "bold"), background="#f0f0f0", foreground="#333333")
        self.title_label.pack(pady=(10, 5))

        # Label para o status geral
        self.status_label = ttk.Label(main_frame, text="Verificando dependências...", 
                                      font=("Inter", 12), background="#f0f0f0", foreground="#555555")
        self.status_label.pack(pady=(5, 10))

        # Barra de progresso indeterminada (animação de "girando")
        self.progress_bar = ttk.Progressbar(main_frame, orient="horizontal", length=250, mode="indeterminate")
        self.progress_bar.pack(pady=10)
        self.progress_bar.start(15) # Inicia a animação (velocidade em milissegundos)

        # Label para detalhes da dependência atual
        self.detail_label = ttk.Label(main_frame, text="", 
                                      font=("Inter", 10, "italic"), background="#f0f0f0", foreground="#777777")
        self.detail_label.pack(pady=(5, 10))

    def update_status(self, message):
        """Atualiza a mensagem principal da splash screen."""
        # Usa root.after para garantir que a atualização ocorra na thread principal do Tkinter
        self.parent.after(0, lambda: self.status_label.config(text=message))
        self.parent.update_idletasks()

    def update_detail(self, message):
        """Atualiza a mensagem de detalhe da splash screen."""
        self.parent.after(0, lambda: self.detail_label.config(text=message))
        self.parent.update_idletasks()

    def stop_progress(self):
        """Para a animação da barra de progresso."""
        self.parent.after(0, self.progress_bar.stop)
        self.parent.update_idletasks()

    def close_splash(self):
        """Fecha a splash screen."""
        self.parent.after(0, self.destroy)
        self.parent.update_idletasks()


def check_and_install_package_with_splash(package_name, import_name, splash_screen, root_window):
    """
    Verifica se um pacote Python está instalado e, se não estiver, tenta instalá-lo.
    Atualiza a splash screen com o status.

    Args:
        package_name (str): O nome do pacote a ser usado com pip (ex: 'beautifulsoup4').
        import_name (str): O nome do módulo como ele é importado no Python (ex: 'bs4').
        splash_screen (SplashScreen): Instância da splash screen para atualização.
        root_window (tk.Tk): A janela principal do Tkinter para agendar atualizações.

    Returns:
        bool: True se o pacote está instalado ou foi instalado com sucesso, False caso contrário.
    """
    logging.info(f"Verificando dependência: {import_name} (pacote pip: {package_name})...")
    
    # Atualiza a splash screen com o status atual
    root_window.after(0, lambda: splash_screen.update_detail(f"Verificando '{import_name}'..."))
    time.sleep(0.1) # Pequeno atraso para o usuário ver a mensagem

    spec = importlib.util.find_spec(import_name)
    if spec is None:
        root_window.after(0, lambda: splash_screen.update_detail(f"Instalando '{package_name}'..."))
        logging.warning(f"❌ '{import_name}' não encontrado. Tentando instalar '{package_name}'...")
        try:
            # Usa sys.executable para garantir que o pip do ambiente atual seja usado
            subprocess.check_call([sys.executable, "-m", "pip", "install", package_name])
            root_window.after(0, lambda: splash_screen.update_detail(f"✅ '{package_name}' instalado com sucesso!"))
            logging.info(f"✅ '{package_name}' instalado com sucesso!")
            return True
        except subprocess.CalledProcessError as e:
            root_window.after(0, lambda: splash_screen.update_status(f"Erro ao instalar '{package_name}'!"))
            root_window.after(0, lambda: splash_screen.update_detail(f"Detalhes: {e}"))
            logging.error(f"🛑 Erro ao instalar '{package_name}': {e}")
            logging.error(f"Por favor, tente instalar manualmente: pip install {package_name}")
            return False
        except Exception as e:
            root_window.after(0, lambda: splash_screen.update_status(f"Erro inesperado ao instalar '{package_name}'!"))
            root_window.after(0, lambda: splash_screen.update_detail(f"Detalhes: {e}"))
            logging.error(f"🛑 Um erro inesperado ocorreu durante a instalação de '{package_name}': {e}")
            return False
    else:
        root_window.after(0, lambda: splash_screen.update_detail(f"✔️ '{import_name}' já instalado."))
        logging.info(f"✔️ '{import_name}' já está instalado.")
        return True

def run_dependency_check_and_launch_app(splash_screen, root_window):
    """
    Executa a verificação e instalação das dependências em uma thread separada.
    Após a conclusão, lança o aplicativo principal ou exibe um erro.
    """
    logging.info("Iniciando verificação e instalação de dependências em segundo plano...")
    
    all_installed = True
    for package_name, import_name in REQUIRED_LIBRARIES:
        if not check_and_install_package_with_splash(package_name, import_name, splash_screen, root_window):
            all_installed = False
            break # Interrompe se uma instalação falhar

    splash_screen.stop_progress() # Para a animação da barra de progresso

    if all_installed:
        root_window.after(0, lambda: splash_screen.update_status("Todas as dependências satisfeitas!"))
        root_window.after(0, lambda: splash_screen.update_detail("Iniciando o aplicativo principal..."))
        time.sleep(1) # Dá um pequeno tempo para o usuário ler a mensagem final
        splash_screen.close_splash() # Fecha a splash screen
        
        # Agenda o lançamento do aplicativo principal após um pequeno atraso
        # Isso garante que a splash screen tenha tempo de fechar completamente
        root_window.after(100, lambda: launch_main_app(root_window)) 
    else:
        root_window.after(0, lambda: splash_screen.update_status("Falha na instalação de dependências!"))
        root_window.after(0, lambda: splash_screen.update_detail("Verifique o console para detalhes e tente instalar manualmente."))
        # Mantém a splash screen aberta por mais tempo para o usuário ver o erro
        root_window.after(5000, splash_screen.close_splash) # Fecha após 5 segundos
        root_window.after(5100, root_window.destroy) # Garante que a janela principal do Tkinter seja destruída

def launch_main_app(root_window):
    """
    Lança o arquivo principal do aplicativo (App_mega_sena_AI.py) como um subprocesso.
    """
    app_path = "App_mega_sena_AI.py"
    if not os.path.exists(app_path):
        messagebox.showerror("Erro Fatal", f"O arquivo principal do aplicativo '{app_path}' não foi encontrado.")
        root_window.destroy() # Garante que a janela principal do Tkinter seja destruída
        return

    try:
        # Usa subprocess.Popen para iniciar o aplicativo sem bloquear a thread atual.
        # Isso é importante para que o script 'biblioteca.py' possa terminar sua execução
        # e liberar recursos, enquanto o 'App_mega_sena_AI.py' roda de forma independente.
        subprocess.Popen([sys.executable, app_path])
        logging.info(f"'{app_path}' iniciado com sucesso!")
        root_window.quit() # Sai corretamente do loop principal do Tkinter
    except Exception as e:
        messagebox.showerror("Erro de Execução", f"Ocorreu um erro ao tentar executar '{app_path}': {e}")
        logging.error(f"❌ Erro ao executar '{app_path}': {e}")
        root_window.destroy() # Garante que a janela principal do Tkinter seja destruída


def main():
    """
    Função principal que inicializa a interface Tkinter e a splash screen.
    """
    # Cria a janela principal do Tkinter, mas a esconde (withdraw)
    # pois a interação será feita pela splash screen.
    root = tk.Tk()
    root.withdraw() 

    # Cria e exibe a splash screen
    splash = SplashScreen(root)

    # Inicia a verificação de dependências e o lançamento do app em uma thread separada.
    # Isso evita que a GUI congele durante a instalação.
    thread = threading.Thread(target=run_dependency_check_and_launch_app, args=(splash, root))
    thread.daemon = True # Permite que a thread seja encerrada quando o programa principal terminar
    thread.start()

    # Inicia o loop principal do Tkinter.
    # Ele permanecerá ativo enquanto a splash screen estiver visível e até que 'root.quit()' seja chamado.
    root.mainloop()

if __name__ == "__main__":
    main()
