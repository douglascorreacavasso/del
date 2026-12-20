import os
import re
import json
import shutil

HISTORICO_FILE = "historico_erro_correcoes.json"

class PythonLearningAI:
    def __init__(self, files):
        self.files = files
        self.report = {}
        # Carrega histórico se existir
        if os.path.exists(HISTORICO_FILE):
            with open(HISTORICO_FILE, "r", encoding="utf-8") as f:
                self.historico = json.load(f)
        else:
            self.historico = {}

    def read_file(self, path):
        with open(path, "r", encoding="utf-8") as f:
            return f.readlines()

    def save_file(self, path, lines):
        with open(path, "w", encoding="utf-8") as f:
            f.writelines(lines)

    def detect_issues(self, lines):
        issues = []
        for i, line in enumerate(lines, 1):
            if "\t" in line:
                issues.append(f"Linha {i}: contém TAB")
            if re.search(r"[^\x20-\x7E\n]", line):
                issues.append(f"Linha {i}: caracteres não-ASCII")
            leading_spaces = len(line) - len(line.lstrip(" "))
            if leading_spaces % 4 != 0:
                issues.append(f"Linha {i}: indentação ({leading_spaces} espaços) não múltipla de 4")
        return issues

    def fix_issues(self, lines):
        # Corrige tabs e remove espaços finais
        fixed = []
        for line in lines:
            line = line.replace("\t", "    ")
            line = line.rstrip() + "\n"
            fixed.append(line)
        return fixed

    def test_code(self, lines):
        # Tenta compilar o código para ver se há erros de sintaxe
        code_str = "".join(lines)
        try:
            compile(code_str, "<string>", "exec")
            return True, None
        except Exception as e:
            return False, str(e)

    def learn_from_issue(self, issue):
        # Salva padrão de erro/correção no histórico
        if issue not in self.historico:
            self.historico[issue] = {"count": 1}
        else:
            self.historico[issue]["count"] += 1

    def process_file(self, path):
        lines = self.read_file(path)
        issues = self.detect_issues(lines)
        fixed_lines = self.fix_issues(lines)

        success, error = self.test_code(fixed_lines)
        attempt = 1
        # se houver erro, tenta aplicar pequenas correções automáticas
        while not success and attempt <= 3:
            # aqui você pode adicionar regras de correção mais inteligentes
            fixed_lines = self.fix_issues(fixed_lines)
            success, error = self.test_code(fixed_lines)
            attempt += 1

        # salva histórico
        for i in issues:
            self.learn_from_issue(i)

        self.report[path] = {"issues": issues, "tested": success, "error": error}

        # gera arquivos
        base, ext = os.path.splitext(path)
        shutil.copy(path, f"{base}_ORIGINAL{ext}")
        self.save_file(f"{base}_CORRIGIDO{ext}", fixed_lines)

    def save_history(self):
        with open(HISTORICO_FILE, "w", encoding="utf-8") as f:
            json.dump(self.historico, f, indent=4)

    def generate_report(self, report_file="relatorio.txt"):
        with open(report_file, "w", encoding="utf-8") as f:
            for file, data in self.report.items():
                f.write(f"Arquivo: {file}\n")
                f.write(f"Issues detectados: {data['issues']}\n")
                f.write(f"Testado com sucesso: {data['tested']}\n")
                if data['error']:
                    f.write(f"Erro: {data['error']}\n")
                f.write("\n")

    def run(self):
        for f in self.files:
            print(f"Processando {f}...")
            self.process_file(f)
        self.save_history()
        self.generate_report()
        print("Processamento finalizado. Histórico e relatório atualizados.")

if __name__ == "__main__":
    python_files = [f for f in os.listdir(".") if f.endswith(".py")]
    ai = PythonLearningAI(python_files)
    ai.run()
