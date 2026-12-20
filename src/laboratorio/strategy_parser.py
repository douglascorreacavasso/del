import re
import json
import logging
import pandas as pd # Necessário para o historical_data no Evaluator
import inspect # Para inspecionar assinaturas de funções

# --- Configuração de Logging ---
# O logging será configurado no módulo principal (estrategias_rastreio.py ou laboratorio_esoterico.py)
# para evitar duplicação de handlers. Aqui, apenas garantimos que o logger exista.
logger = logging.getLogger(__name__)

# --- Funções para Geração de Conjuntos Dinâmicos (Ex: para matriz 6x10) ---
def _generate_moldura_6x10():
    """Gera o conjunto de números que formam a moldura de uma matriz 6x10."""
    frame_set = set()
    rows, cols = 6, 10
    for r in range(rows):
        for c in range(cols):
            num = r * cols + c + 1
            if r == 0 or r == rows - 1 or c == 0 or c == cols - 1:
                frame_set.add(num)
    return frame_set

def _generate_l_shape_6x10():
    """Gera o conjunto de números que formam um 'L' em uma matriz 6x10."""
    l_shape_set = set()
    rows, cols = 6, 10
    # Primeira linha
    for c in range(cols):
        l_shape_set.add(1 * cols + c + 1) # Linha 1 (índice 0)
    # Primeira coluna (excluindo o 1 já adicionado)
    for r in range(1, rows):
        l_shape_set.add(r * cols + 1) # Coluna 1 (índice 0)
    return l_shape_set

# Conjuntos pré-definidos (agora podem ser gerados por funções)
PREDEFINED_SETS = {
    "FIBONACCI_SET": {1, 2, 3, 5, 8, 13, 21, 34, 55},
    "PRIMOS_SET": {2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59},
    "MOLDURA_MATRIX": _generate_moldura_6x10(), # Chamada da função para gerar o conjunto
    "L_SHAPE_MATRIX": _generate_l_shape_6x10(), # Chamada da função para gerar o conjunto
}

# --- Funções Auxiliares para a Mini-Linguagem (Seguras) ---
# Estas funções implementam a lógica real por trás das palavras-chave da mini-linguagem.
# Elas devem ser puras e não ter efeitos colaterais na UI ou no sistema de arquivos.
# As funções recebem **kwargs para flexibilidade do avaliador.

def fn_IS_PRIME(*, n, **_):
    """Verifica se um número é primo."""
    if n < 2: return False
    for i in range(2, int(n**0.5) + 1):
        if n % i == 0: return False
    return True

def fn_IS_FIBONACCI(*, n, predefined_sets, **_):
    """Verifica se um número é Fibonacci."""
    return n in predefined_sets["FIBONACCI_SET"]

def fn_IS_MOLDURA(*, n, predefined_sets, **_):
    """Verifica se um número está na moldura da matriz 6x10."""
    return n in predefined_sets["MOLDURA_MATRIX"]

def fn_IS_L_SHAPE(*, n, predefined_sets, **_):
    """Verifica se um número está no formato L da matriz 6x10."""
    return n in predefined_sets["L_SHAPE_MATRIX"]

def fn_CONTAINS_ANY(*, current_numbers, predefined_sets, target, **_):
    """Verifica se a lista de números atual contém algum número de um conjunto pré-definido."""
    if isinstance(target, str):
        target_set = predefined_sets.get(target, set())
    elif isinstance(target, (list, set)):
        target_set = set(target)
    else:
        logger.warning(f"Tipo de target inválido para CONTAINS_ANY: {type(target)}")
        return False
    return any(num in target_set for num in current_numbers)

def fn_COUNT_IN_SET(*, current_numbers, predefined_sets, target, **_):
    """Conta quantos números da lista atual estão em um conjunto pré-definido."""
    if isinstance(target, str):
        target_set = predefined_sets.get(target, set())
    elif isinstance(target, (list, set)):
        target_set = set(target)
    else:
        logger.warning(f"Tipo de target inválido para COUNT_IN_SET: {type(target)}")
        return 0
    return sum(1 for num in current_numbers if num in target_set)

def fn_SUM_NUMBERS(*, current_numbers, **_):
    """Soma os números de uma lista."""
    return sum(current_numbers)

def fn_AVERAGE_NUMBERS(*, current_numbers, **_):
    """Calcula a média dos números de uma lista."""
    if not current_numbers: return 0
    return sum(current_numbers) / len(current_numbers)

def fn_HAS_PAIR(*, current_numbers, **_):
    """Verifica se há pelo menos um par de números consecutivos no sorteio."""
    sorted_numbers = sorted(current_numbers)
    for i in range(len(sorted_numbers) - 1):
        if sorted_numbers[i+1] - sorted_numbers[i] == 1:
            return True
    return False

def fn_HAS_SEQUENCE(*, current_numbers, length, **_):
    """Verifica se há uma sequência de 'length' números consecutivos no sorteio."""
    sorted_numbers = sorted(current_numbers)
    count = 1
    for i in range(len(sorted_numbers) - 1):
        if sorted_numbers[i+1] - sorted_numbers[i] == 1:
            count += 1
        else:
            count = 1
        if count >= length:
            return True
    return False

def fn_GET_PREVIOUS_CONTEST_NUMBERS(*, historical_data, contest_id, offset, **_):
    """
    Retorna os números do concurso anterior com um dado offset.
    Requer 'historical_data' como um DataFrame com colunas 'concurso' e 'numbers'.
    """
    if historical_data is None or historical_data.empty:
        logger.warning("Dados históricos não disponíveis para GET_PREVIOUS_CONTEST_NUMBERS.")
        return []
    
    # current_contest_id pode ser fictício para testes
    if contest_id is None: 
        if not historical_data.empty:
            # Para testes, se não há um contest_id real, pega o último como referência
            current_idx = historical_data.index[-1]
        else:
            return []
    else:
        current_idx_series = historical_data[historical_data['concurso'] == contest_id].index
        if current_idx_series.empty:
            logger.warning(f"Concurso {contest_id} não encontrado nos dados históricos.")
            return []
        current_idx = current_idx_series[0] # Pega o primeiro índice se houver múltiplos

    prev_idx = current_idx - offset
    if prev_idx < 0 or prev_idx >= len(historical_data):
        logger.warning(f"Não há concurso com offset {offset} para o concurso {contest_id or 'fictício'}.")
        return []
    
    numbers_str = historical_data.loc[prev_idx, 'numbers']
    try:
        # numbers_str pode ser uma string JSON "[1,2,3]" ou já uma lista/tuple
        return json.loads(numbers_str) if isinstance(numbers_str, str) else list(numbers_str)
    except (json.JSONDecodeError, TypeError):
        logger.error(f"Erro ao decodificar números históricos: {numbers_str}. Esperado JSON string ou lista.")
        return []

def fn_IN_SET(*, n, predefined_sets, target, **_):
    """Verifica se um número 'n' está em um conjunto 'target'."""
    if isinstance(target, str):
        target_set = predefined_sets.get(target, set())
    elif isinstance(target, (list, set)):
        target_set = set(target)
    else:
        logger.warning(f"Tipo de target inválido para IN_SET: {type(target)}")
        return False
    return n in target_set

def fn_ODD_COUNT(*, current_numbers, **_):
    """Conta quantos números ímpares há na lista atual."""
    return sum(1 for n in current_numbers if n % 2 != 0)

def fn_EVEN_COUNT(*, current_numbers, **_):
    """Conta quantos números pares há na lista atual."""
    return sum(1 for n in current_numbers if n % 2 == 0)

def fn_HIGH_LOW_BALANCE(*, current_numbers, threshold, **_):
    """
    Verifica se a quantidade de números altos ( > threshold) e baixos (<= threshold)
    está equilibrada (diferença <= 1).
    """
    if not current_numbers: return False
    high_count = sum(1 for n in current_numbers if n > threshold)
    low_count = len(current_numbers) - high_count
    return abs(high_count - low_count) <= 1

def fn_ANY_REPEATS(*, current_numbers, historical_data, contest_id, offset_count, **_):
    """
    Verifica se algum número em current_numbers repete em qualquer um dos
    'offset_count' concursos anteriores.
    """
    if historical_data is None or historical_data.empty:
        logger.warning("Dados históricos não disponíveis para ANY_REPEATS.")
        return False
    
    # Encontra o índice do concurso atual
    current_idx_series = historical_data[historical_data['concurso'] == contest_id].index
    if current_idx_series.empty:
        logger.warning(f"Concurso {contest_id} não encontrado nos dados históricos para ANY_REPEATS.")
        return False
    current_idx = current_idx_series[0]

    current_set = set(current_numbers)
    for i in range(1, offset_count + 1):
        prev_idx = current_idx - i
        if prev_idx < 0 or prev_idx >= len(historical_data):
            continue # Não há concursos anteriores suficientes

        numbers_str = historical_data.loc[prev_idx, 'numbers']
        try:
            prev_numbers = json.loads(numbers_str) if isinstance(numbers_str, str) else list(numbers_str)
            if any(num in current_set for num in prev_numbers):
                return True
        except (json.JSONDecodeError, TypeError):
            logger.error(f"Erro ao decodificar números históricos para ANY_REPEATS: {numbers_str}.")
            continue
    return False


# Mapeamento das funções "built-in" para o avaliador AST
BUILTINS = {
    "CONTAINS_ANY": fn_CONTAINS_ANY,
    "COUNT_IN_SET": fn_COUNT_IN_SET,
    "SUM_NUMBERS": fn_SUM_NUMBERS,
    "AVERAGE_NUMBERS": fn_AVERAGE_NUMBERS,
    "HAS_PAIR": fn_HAS_PAIR,
    "HAS_SEQUENCE": fn_HAS_SEQUENCE,
    "GET_PREVIOUS_CONTEST_NUMBERS": fn_GET_PREVIOUS_CONTEST_NUMBERS,
    "IS_PRIME": fn_IS_PRIME,
    "IS_FIBONACCI": fn_IS_FIBONACCI,
    "IS_MOLDURA": fn_IS_MOLDURA,
    "IS_L_SHAPE": fn_IS_L_SHAPE,
    "IN_SET": fn_IN_SET, # Novo built-in
    "ODD_COUNT": fn_ODD_COUNT, # Novo built-in
    "EVEN_COUNT": fn_EVEN_COUNT, # Novo built-in
    "HIGH_LOW_BALANCE": fn_HIGH_LOW_BALANCE, # Novo built-in
    "ANY_REPEATS": fn_ANY_REPEATS, # Novo built-in
}

# --- AST Classes ---
class Expr:
    """Base class for all AST nodes."""
    pass

class Number(Expr):
    """Represents a numeric literal."""
    def __init__(self, value):
        self.value = int(value)
    def __repr__(self): return f"Number({self.value})"

class Identifier(Expr):
    """Represents an identifier (e.g., set names)."""
    def __init__(self, name):
        self.name = name
    def __repr__(self): return f"Identifier({self.name})"

class UnaryOp(Expr):
    """Represents a unary operation (e.g., NOT)."""
    def __init__(self, op, right):
        self.op = op
        self.right = right
    def __repr__(self): return f"UnaryOp({self.op}, {self.right})"

class BinaryOp(Expr):
    """Represents a binary operation (e.g., AND, OR, ==, >)."""
    def __init__(self, left, op, right):
        self.left = left
        self.op = op
        self.right = right
    def __repr__(self): return f"BinaryOp({self.left}, {self.op}, {self.right})"

class Call(Expr):
    """Represents a function call."""
    def __init__(self, name, args):
        self.name = name
        self.args = args
    def __repr__(self): return f"Call({self.name}, {self.args})"

# --- Tokenizer ---
class Token:
    """Represents a lexical token."""
    def __init__(self, type, value, line=None, col=None):
        self.type = type
        self.value = value
        self.line = line
        self.col = col
    def __repr__(self):
        return f"Token({self.type}, '{self.value}', L{self.line}C{self.col})"

class Tokenizer:
    """Converts a string into a stream of tokens."""
    KEYWORDS = {"AND", "OR", "NOT"}
    FUNCTIONS = set(BUILTINS.keys())
    
    def __init__(self, text):
        self.text = text
        self.pos = 0
        self.line = 1
        self.col = 1
        self.tokens = self._tokenize()

    def _tokenize(self):
        tokens = []
        token_patterns = [
            (r'\s+', None), # Whitespace
            (r'\(', 'LPAREN'),
            (r'\)', 'RPAREN'),
            (r',', 'COMMA'),
            (r'==', 'EQ'),
            (r'!=', 'NEQ'),
            (r'>=', 'GTE'),
            (r'<=', 'LTE'),
            (r'>', 'GT'),
            (r'<', 'LT'),
            (r'\b(AND|OR|NOT)\b', 'KEYWORD'), # Case-insensitive keywords
            (r'\b[A-Z_][A-Z0-9_]*\b', 'IDENTIFIER'), # Functions, Set names
            (r'\b\d+\b', 'NUMBER'),
        ]
        
        # Compile patterns for efficiency
        compiled_patterns = [(re.compile(pattern, re.IGNORECASE if token_type == 'KEYWORD' else 0), token_type) 
                             for pattern, token_type in token_patterns]

        while self.pos < len(self.text):
            match = None
            for pattern, token_type in compiled_patterns:
                m = pattern.match(self.text, self.pos)
                if m:
                    value = m.group(0)
                    if token_type is not None: # Not whitespace
                        if token_type == 'KEYWORD':
                            tokens.append(Token(value.upper(), value, self.line, self.col))
                        elif token_type == 'IDENTIFIER' and value.upper() in self.FUNCTIONS:
                             tokens.append(Token('FUNCTION', value.upper(), self.line, self.col))
                        else:
                            tokens.append(Token(token_type, value, self.line, self.col))
                    
                    # Update position and column
                    lines_matched = value.count('\n')
                    if lines_matched > 0:
                        self.line += lines_matched
                        self.col = len(value) - value.rfind('\n')
                    else:
                        self.col += len(value)
                    self.pos = m.end(0)
                    match = True
                    break
            
            if not match:
                raise SyntaxError(f"Token desconhecido na linha {self.line}, coluna {self.col}: '{self.text[self.pos]}'")
        
        tokens.append(Token('EOF', '', self.line, self.col)) # End of File token
        return tokens

    def get_tokens(self):
        return self.tokens

class ParseError(Exception):
    """Custom exception for parsing errors."""
    def __init__(self, message, line=None, col=None):
        super().__init__(message)
        self.line = line
        self.col = col
        self.message = message
    
    def __str__(self):
        if self.line is not None and self.col is not None:
            return f"Erro de sintaxe (linha {self.line}, coluna {self.col}): {self.message}"
        return f"Erro de sintaxe: {self.message}"

# --- Parser (Recursive Descent) ---
class StrategyAstParser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.current_token_idx = 0
    
    def _current_token(self):
        # Ensure we don't go out of bounds when accessing tokens
        if self.current_token_idx >= len(self.tokens):
            # This should ideally not happen if EOF is handled correctly,
            # but as a safeguard, return EOF if past the end.
            # This can prevent IndexError if _eat is called on EOF and then _advance is called.
            return Token('EOF', '', self.tokens[-1].line, self.tokens[-1].col) 
        return self.tokens[self.current_token_idx]

    def _advance(self):
        # Only advance if not at the very last token (EOF)
        if self.current_token_idx < len(self.tokens) - 1:
            self.current_token_idx += 1
        return self._current_token()

    def _eat(self, token_type):
        token = self._current_token()
        if token.type == token_type:
            # Advance only if there are more tokens to process AFTER the current one.
            # This handles EOF correctly: if current is EOF, we don't advance.
            if self.current_token_idx < len(self.tokens) - 1: # Corrected logic
                self.current_token_idx += 1
            return token
        else:
            raise ParseError(f"Esperava '{token_type}', mas encontrou '{token.type}' ('{token.value}')", 
                             token.line, token.col)

    def parse(self) -> Expr:
        """Entry point for parsing."""
        node = self._parse_expr()
        self._eat('EOF')
        return node

    def _parse_expr(self) -> Expr:
        return self._parse_or_expr()

    def _parse_or_expr(self) -> Expr:
        node = self._parse_and_expr()
        while self._current_token().type == 'OR':
            op = self._eat('OR').value
            right = self._parse_and_expr()
            node = BinaryOp(node, op, right)
        return node

    def _parse_and_expr(self) -> Expr:
        node = self._parse_not_expr()
        while self._current_token().type == 'AND':
            op = self._eat('AND').value
            right = self._parse_not_expr()
            node = BinaryOp(node, op, right)
        return node

    def _parse_not_expr(self) -> Expr:
        if self._current_token().type == 'NOT':
            op = self._eat('NOT').value
            right = self._parse_cmp_expr()
            return UnaryOp(op, right)
        return self._parse_cmp_expr()

    def _parse_cmp_expr(self) -> Expr:
        node = self._parse_primary()
        comp_ops = {'EQ', 'NEQ', 'GT', 'LT', 'GTE', 'LTE'}
        if self._current_token().type in comp_ops:
            op_token = self._eat(self._current_token().type)
            op = op_token.value
            right = self._parse_primary()
            node = BinaryOp(node, op, right)
        return node

    def _parse_primary(self) -> Expr:
        token = self._current_token()
        if token.type == 'NUMBER':
            return Number(self._eat('NUMBER').value)
        elif token.type == 'IDENTIFIER':
            return Identifier(self._eat('IDENTIFIER').value)
        elif token.type == 'FUNCTION':
            return self._parse_function_call()
        elif token.type == 'LPAREN':
            self._eat('LPAREN')
            node = self._parse_expr()
            self._eat('RPAREN')
            return node
        else:
            raise ParseError(f"Esperava número, identificador, função ou '(', mas encontrou '{token.type}' ('{token.value}')", 
                             token.line, token.col)

    def _parse_function_call(self) -> Call:
        func_name = self._eat('FUNCTION').value
        self._eat('LPAREN')
        args = []
        if self._current_token().type != 'RPAREN':
            args.append(self._parse_expr())
            while self._current_token().type == 'COMMA':
                self._eat('COMMA')
                args.append(self._parse_expr())
        self._eat('RPAREN')
        return Call(func_name, args)

# --- Evaluator (Visitor Pattern) ---
class Evaluator:
    def __init__(self, predefined_sets, builtin_funcs, historical_data):
        self.predefined_sets = predefined_sets
        self.builtin = builtin_funcs
        self.historical_data = historical_data
        self.trace_log = [] # Para o modo de trace

    def _call_builtin(self, name, evaluated_args, current_numbers, contest_id, trace):
        """
        Chama uma função built-in de forma robusta, mapeando argumentos
        usando inspect.signature.
        """
        func = self.builtin.get(name)
        if not func:
            raise ValueError(f"Função não permitida: {name}")
        
        base_kwargs = {
            "current_numbers": current_numbers,
            "predefined_sets": self.predefined_sets,
            "historical_data": self.historical_data,
            "contest_id": contest_id,
        }
        
        sig = inspect.signature(func)
        kwargs = dict(base_kwargs)
        
        # Mapeia argumentos posicionais/keyword-only da função para evaluated_args
        arg_idx = 0
        for param in sig.parameters.values():
            if param.kind == param.POSITIONAL_OR_KEYWORD or param.kind == param.KEYWORD_ONLY:
                if param.name in base_kwargs:
                    continue # Já preenchido por base_kwargs
                
                if arg_idx < len(evaluated_args):
                    kwargs[param.name] = evaluated_args[arg_idx]
                    arg_idx += 1
                elif param.default is inspect.Parameter.empty:
                    raise ValueError(f"Argumento obrigatório '{param.name}' ausente para a função '{name}'.")
        
        return func(**kwargs)

    def eval(self, node, current_numbers, contest_id, trace=False):
        """
        Avalia um nó da AST.
        Se trace=True, registra os passos da avaliação.
        """
        if trace:
            # Limpa o log de trace no início da avaliação principal
            if isinstance(node, Expr): # Só limpa se for o nó raiz da expressão
                self.trace_log = [] 

        result = None
        node_repr = repr(node) # Representação do nó para o trace

        if isinstance(node, Number):
            result = node.value
        elif isinstance(node, Identifier):
            # Identifiers represent names of sets (e.g., FIBONACCI_SET).
            # Return the name as a string; the built-in functions will resolve it.
            result = node.name
        elif isinstance(node, UnaryOp):
            val = self.eval(node.right, current_numbers, contest_id, trace)
            if node.op.upper() == "NOT": result = not bool(val)
            else: raise ValueError(f"Operador unário não suportado: {node.op}")
        elif isinstance(node, BinaryOp):
            left = self.eval(node.left, current_numbers, contest_id, trace)
            # Short-circuit for AND/OR
            if node.op.upper() == "AND":
                result = bool(left) and bool(self.eval(node.right, current_numbers, contest_id, trace))
            elif node.op.upper() == "OR":
                result = bool(left) or bool(self.eval(node.right, current_numbers, contest_id, trace))
            else:
                right = self.eval(node.right, current_numbers, contest_id, trace)
                result = self._cmp(left, node.op, right)
        elif isinstance(node, Call):
            # Avalia argumentos primeiro
            evaluated_args = [self.eval(a, current_numbers, contest_id, trace) for a in node.args]
            result = self._call_builtin(node.name, evaluated_args, current_numbers, contest_id, trace)
        else:
            raise ValueError(f"Nó de AST desconhecido: {type(node)}")

        if trace:
            self.trace_log.append((node_repr, result))
        
        return result

    def _cmp(self, a, op, b):
        """Performs comparison operations."""
        if   op == "==": return a == b
        elif op == "!=": return a != b
        elif op == ">":  return a > b
        elif op == "<":  return a < b
        elif op == ">=": return a >= b
        elif op == "<=": return a <= b
        raise ValueError(f"Operador de comparação não suportado: {op}")

# --- Strategy Engine (Orchestrator) ---
class StrategyEngine:
    def __init__(self, predefined_sets, builtins, historical_data=None):
        self.predefined_sets = predefined_sets
        self.builtins = builtins
        self.historical_data = historical_data
        self.evaluator = Evaluator(self.predefined_sets, self.builtins, self.historical_data)

    def run(self, logic_string, current_numbers, contest_id=None, trace=False):
        """
        Parses the logic string, builds the AST, and evaluates it.
        Raises ParseError or ValueError on failure.
        Retorna (resultado, log_trace) se trace=True, senão apenas resultado.
        """
        try:
            tokenizer = Tokenizer(logic_string)
            tokens = tokenizer.get_tokens()
            
            parser = StrategyAstParser(tokens)
            ast = parser.parse()
            
            # Update historical data in evaluator if it changed
            self.evaluator.historical_data = self.historical_data 

            result = self.evaluator.eval(ast, current_numbers, contest_id, trace)
            
            if trace:
                return result, self.evaluator.trace_log
            return result
        except (ParseError, ValueError, SyntaxError) as e:
            logger.error(f"Erro ao executar estratégia: {e}")
            raise # Re-raise the specific error for UI to handle
        except Exception as e:
            logger.critical(f"Erro inesperado no StrategyEngine: {e}", exc_info=True)
            raise ValueError(f"Erro inesperado ao processar a lógica: {e}")

