import numpy as np
import matplotlib.pyplot as plt

# Parâmetros
n_points = 5000  # Aumentamos o número de pontos para um padrão mais denso e completo
phi = (1 + np.sqrt(5)) / 2  # Proporção áurea
angle_step = 2 * np.pi / phi**2 # Ângulo de rotação para cada ponto

# --- NOVO: Adicionar um deslocamento inicial para o raio ---
raio_inicial_deslocamento = 500  # Aumente este valor para um 'olho' maior

# Arrays para armazenar as coordenadas de todos os pontos
x_points = np.zeros(n_points)
y_points = np.zeros(n_points)

# Calcular a posição de cada ponto
for i in range(n_points):
    angle = i * angle_step
    # O raio agora inclui um deslocamento
    radius = np.sqrt(i + raio_inicial_deslocamento)
    x_points[i] = radius * np.cos(angle)
    y_points[i] = radius * np.sin(angle)

# --- Gerar e plotar as múltiplas linhas das espirais ---
fib_left = 21  # Número de Fibonacci para as espirais "azuis"
fib_right = 34 # Número de Fibonacci para as espirais "vermelhas"

# Configurar a figura com fundo preto
fig, ax = plt.subplots(figsize=(10, 10))
fig.patch.set_facecolor('black')
ax.set_facecolor('black')
ax.axis('equal')
ax.axis('off')
ax.set_title('Padrão de Espirais com "Olho de Furacão"', color='white')

# Loop para plotar as espirais "azuis" (no sentido anti-horário)
for start_point in range(fib_left):
    x_spiral = []
    y_spiral = []
    for i in range(start_point, n_points, fib_left):
        x_spiral.append(x_points[i])
        y_spiral.append(y_points[i])
    ax.plot(x_spiral, y_spiral, color='blue', linewidth=1, alpha=0.7)

# Loop para plotar as espirais "vermelhas" (no sentido horário)
for start_point in range(fib_right):
    x_spiral = []
    y_spiral = []
    for i in range(start_point, n_points, fib_right):
        x_spiral.append(x_points[i])
        y_spiral.append(y_points[i])
    ax.plot(x_spiral, y_spiral, color='red', linewidth=1, alpha=0.7)

# Opcional: plotar os pontos em cinza no fundo para dar contexto
ax.scatter(x_points, y_points, s=1, color='gray', alpha=0.2)

# Salvar a imagem PNG
plt.savefig('espiral_olho_furacao.png', dpi=300, bbox_inches='tight', facecolor='black')
plt.show()
