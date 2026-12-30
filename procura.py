import heapq
from collections import deque

from mundo import Mundo


def procura_BFS(mundo, inicio, objetivo):
    """Procura em largura (não informada).
    Devolve (caminho, custo, expandidos), ou None se não houver caminho agora.
    caminho é a lista de lugares de inicio até objetivo.
    """
    q = [inicio] # lista de espera, lugares que ainda vamos visitar
    visited = {inicio} # lugares visitados, nao tem pq voltar atras
    origin = {inicio: inicio} # como que chegamos nesse ponto, vim do lugar x parar no y
    custo_ate = {inicio: 0} # quanto custou para chegar em cada lugar
    expandidos = 0 # quantos nós foram expandidos

    while len(q) > 0:
        cur_node = q[0]
        q = q[1:] # a mesma lista so que sem o primeiro

        if cur_node == objetivo: #se chegar no objetivo para
            break

        expandidos += 1
        
        for node, custo in mundo.vizinhos(cur_node):
            if node not in visited:
                visited.add(node)
                q.append(node)
                origin[node] = cur_node
                custo_ate[node] = custo_ate[cur_node] + custo

    if objetivo not in origin:
        return None

    path = []
    path_cur_node = objetivo
    while True:
        path.insert(0, path_cur_node)
        if path_cur_node == origin[path_cur_node]:
            break
        path_cur_node = origin[path_cur_node]
    return path, custo_ate[objetivo], expandidos


def procura_ae(mundo, inicio, objetivo, h):
    """Procura A* (informada).
    h(lugar, objetivo) é a heurística: estima quanto falta até ao objetivo.
    Devolve (caminho, custo, expandidos).
    """
    fila = []
    contador = 0 # em caso de empate, vai sair o que entrou primeiro
    custo_ate = {inicio: 0} # quanto custou para chegar em cada lugar
    heapq.heappush(fila, (h(inicio, objetivo) + custo_ate[inicio], contador, inicio))
    fechados = set() # lugares visitados, nao tem pq voltar atras
    origin = {inicio: inicio} # como que chegamos nesse ponto, vim do lugar x parar no y
    expandidos = 0 # quantos nós foram expandidos

    while len(fila) > 0:
        _, _, cur_node = heapq.heappop(fila)

        if cur_node == objetivo:
            break

        if cur_node in fechados:
            continue

        expandidos += 1
        fechados.add(cur_node)

        for node, custo in mundo.vizinhos(cur_node):
            contador+=1
            novo_custo = custo_ate[cur_node] + custo
            if node not in custo_ate or novo_custo < custo_ate[node]: # verifica se ele nao existe ou novo custo
                custo_ate[node] = novo_custo
                origin[node] = cur_node
                heapq.heappush(fila, (novo_custo + h(node, objetivo), contador, node)) #ja atualiza a fila automaticamente

    if objetivo not in origin: # nao existe caminho agora (porta fechada)
        return None

    path = []
    path_cur_node = objetivo
    while True:
        path.insert(0, path_cur_node)
        if path_cur_node == origin[path_cur_node]:
            break
        path_cur_node = origin[path_cur_node]
    return path, custo_ate[objetivo], expandidos

def procura_dijkstra(mundo, inicio, objetivo):
    """Procura A* (informada).
    h(lugar, objetivo) é a heurística: estima quanto falta até ao objetivo.
    Devolve (caminho, custo, expandidos).
    """
    fila = []
    contador = 0 # em caso de empate, vai sair o que entrou primeiro
    custo_ate = {inicio: 0} # quanto custou para chegar em cada lugar
    heapq.heappush(fila, (custo_ate[inicio], contador, inicio))
    fechados = set() # lugares visitados, nao tem pq voltar atras
    origin = {inicio: inicio} # como que chegamos nesse ponto, vim do lugar x parar no y
    expandidos = 0 # quantos nós foram expandidos

    while len(fila) > 0:
        _, _, cur_node = heapq.heappop(fila)

        if cur_node == objetivo:
            break

        if cur_node in fechados:
            continue

        expandidos += 1
        fechados.add(cur_node)

        for node, custo in mundo.vizinhos(cur_node):
            contador+=1
            novo_custo = custo_ate[cur_node] + custo
            if node not in custo_ate or novo_custo < custo_ate[node]: # verifica se ele nao existe ou novo custo
                custo_ate[node] = novo_custo
                origin[node] = cur_node
                heapq.heappush(fila, (novo_custo, contador, node)) #ja atualiza a fila automaticamente

    if objetivo not in origin: # nao existe caminho agora (porta fechada)
        return None

    path = []
    path_cur_node = objetivo
    while True:
        path.insert(0, path_cur_node)
        if path_cur_node == origin[path_cur_node]:
            break
        path_cur_node = origin[path_cur_node]
    return path, custo_ate[objetivo], expandidos


def manhattan(a, b):
    """Heurística: distância Manhattan entre dois lugares (x, y)."""
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def vizinhos_sem_portas_ou_barreiras(mundo, no):
    """Vizinhos de `no` ignorando o estado das portas e barreiras (problema relaxado)."""
    return mundo.arestas[no]


def heuristica_relaxada(mundo, objetivo):
    """BFS a partir do objetivo, ignorando portas e barreiras.
    Devolve um dicionário {lugar: passos até ao objetivo}.
    """
    q = deque([objetivo]) # lista de espera, lugares que ainda vamos visitar
    visited = {objetivo} # lugares visitados, nao tem pq voltar atras
    custo_ate = {objetivo: 0} # quanto custou para chegar em cada lugar

    while len(q) > 0:
        cur_node = q.popleft() # tira o primeiro da fila

        for node, custo in vizinhos_sem_portas_ou_barreiras(mundo, cur_node):
            if node not in visited:
                visited.add(node)
                q.append(node)
                custo_ate[node] = custo_ate[cur_node] + custo

    return custo_ate


def criar_h_relaxada(mundo, objetivo):
    """Devolve a heurística h(lugar, obj) baseada no problema relaxado.
    A tabela de distâncias é calculada uma vez para este objetivo.
    """
    distancia = heuristica_relaxada(mundo, objetivo)   # função que devolve o dicionário completo
    def h(lugar, obj):
        return distancia.get(lugar, 1000)
    return h
    


if __name__ == "__main__":
    from mundo import MAPA_GRANDE   # só existe na cópia do mundo.py com o mapa grande

    mundo = Mundo(MAPA_GRANDE, seed=4)
    inicio = (5, 13)
    destino = (39, 15)

    intrusos = [destino]
    drones = [inicio]
    print(mundo.desenhar(drones, intrusos))

    resultados = {
        "BFS":          procura_BFS(mundo, inicio, destino),
        "Dijsktra":     procura_dijkstra(mundo, inicio, destino),
        "A* reta":      procura_ae(mundo, inicio, destino, Mundo.distancia_reta),
        "A* manhattan": procura_ae(mundo, inicio, destino, manhattan),
        "A* relaxada":  procura_ae(mundo, inicio, destino, criar_h_relaxada(mundo, destino)),
    }

    print(f"\n{'Algoritmo':<15}{'Custo':>8}{'Expandidos':>13}")
    print("-" * 36)
    for nome, r in resultados.items():
        if r is None:
            print(f"{nome:<15}{'sem caminho':>21}")
        else:
            caminho, custo, expandidos = r
            print(f"{nome:<15}{custo:>8}{expandidos:>13}")