"""
Parte A do trabalho de IA: o mundo (edifício) e a dinâmica das portas.

Como funciona
-------------
O edifício é desenhado em texto, um caractere por célula. Cada célula que não
é parede vira um nó do grafo, identificado pela sua posição (x, y). Células
vizinhas (cima, baixo, esquerda e direita) ficam ligadas por uma aresta de
custo 1.

A cada tick, portas e barreiras podem abrir ou fechar, e estações de recarga
podem sair de serviço ou voltar. Uma porta ou barreira só fecha se todos os
intrusos continuarem com caminho até uma saída, porque o enunciado diz que
existe sempre uma rota de fuga. Lugares ocupados por agentes nunca fecham.

Legenda do mapa (vale para o arquivo de entrada e para o desenho)
------------------------------------------------------------------
    #      parede
    .      corredor
    p / P  porta aberta / fechada
    x / X  barreira desligada (deixa passar) / ligada (bloqueia)
    R / r  estação de recarga disponível / indisponível
    B      bem que os intrusos querem roubar
    S      saída
    D, I   drone e intruso (só aparecem no desenho)

Uso rápido (para as partes B e C)
---------------------------------
    from mundo import Mundo, MAPA_EXEMPLO

    mundo = Mundo(MAPA_EXEMPLO, seed=1)
    mundo.vizinhos((1, 1))       # [((2, 1), 1), ((1, 2), 1)], ou seja, (vizinho, custo)
    mundo.lugares("saida")       # [(1, 1), (19, 5)]
    mundo.distancia_reta(a, b)   # útil para as heurísticas do A*
    mundo.detecta(drone, intruso, alcance=4)
    eventos = mundo.avancar_tick(intrusos=[...], drones=[...])
    print(mundo.desenhar(drones=[...], intrusos=[...]))

Demonstração:  python mundo.py      (ou  python mundo.py 20  para ver 20 ticks)
"""

import math
import random
import sys
import textwrap
from collections import deque

PAREDE = "#"

# símbolo do mapa -> tipo do lugar
TIPOS = {
    ".": "corredor",
    "p": "porta", "P": "porta",
    "x": "barreira", "X": "barreira",
    "R": "recarga", "r": "recarga",
    "B": "bem",
    "S": "saida",
}

# direita, esquerda, baixo, cima
MOVIMENTOS = ((1, 0), (-1, 0), (0, 1), (0, -1))


class Mundo:
    def __init__(self, mapa, seed=None, prob_porta=0.1, prob_barreira=0.05, prob_recarga=0.02):
        """
        mapa:          texto com o desenho do edifício (ver legenda no topo)
        seed:          com a mesma seed, as portas mudam sempre da mesma forma
        prob_porta:    chance de cada porta mudar de estado em cada tick
        prob_barreira: chance de cada barreira mudar de estado em cada tick
        prob_recarga:  chance de cada recarga sair de serviço ou voltar em cada tick
        """
        self.rng = random.Random(seed)
        self.prob = {"porta": prob_porta, "barreira": prob_barreira}
        self.prob_recarga = prob_recarga
        self.tick = 0

        self.tipo = {}           # (x, y) -> "corredor", "porta", "bem", ...
        self.aberto = {}         # portas e barreiras: (x, y) -> True se deixa passar
        self.recarga_ativa = {}  # recargas: (x, y) -> True se está funcionando
        self.arestas = {}        # (x, y) -> [(vizinho, custo), ...] sem olhar portas

        linhas = textwrap.dedent(mapa).strip("\n").splitlines()
        self.altura = len(linhas)
        self.largura = max(len(linha) for linha in linhas)

        for y, linha in enumerate(linhas):
            for x, simbolo in enumerate(linha):
                if simbolo in (PAREDE, " "):
                    continue
                if simbolo not in TIPOS:
                    raise ValueError(f"Símbolo desconhecido {simbolo!r} na posição ({x}, {y})")
                no = (x, y)
                self.tipo[no] = TIPOS[simbolo]
                if simbolo in "pPxX":
                    self.aberto[no] = simbolo.islower()
                elif simbolo in "Rr":
                    self.recarga_ativa[no] = simbolo.isupper()

        # liga cada lugar aos lugares ao lado, com custo 1
        for (x, y) in self.tipo:
            self.arestas[(x, y)] = [
                ((x + dx, y + dy), 1)
                for dx, dy in MOVIMENTOS
                if (x + dx, y + dy) in self.tipo
            ]

    # ------------------------------------------------------------------
    # Funções que as partes B (procura e drones) e C (intrusos) vão usar
    # ------------------------------------------------------------------

    def passavel(self, no):
        """True se dá para entrar neste lugar agora (não é parede nem porta fechada)."""
        return no in self.tipo and self.aberto.get(no, True)

    def vizinhos(self, no):
        """Lugares ao lado de `no` por onde dá para passar agora: [(vizinho, custo), ...]."""
        return [(v, custo) for v, custo in self.arestas[no] if self.passavel(v)]

    def lugares(self, tipo):
        """Todos os lugares de um tipo. Exemplo: mundo.lugares("bem")."""
        return [no for no, t in self.tipo.items() if t == tipo]

    def recargas_disponiveis(self):
        """Estações de recarga que estão funcionando neste tick."""
        return [no for no, ativa in self.recarga_ativa.items() if ativa]

    # para nao ter que usar o self distrancia_reta(self, a, b)
    @staticmethod 
    def distancia_reta(a, b):
        """Distância em linha reta entre dois lugares (nunca é maior que o caminho real)."""
        return math.dist(a, b)

    def recolher_bem(self, no):
        """Chamar quando um intruso pega um bem: o lugar passa a ser corredor."""
        if self.tipo.get(no) == "bem":
            self.tipo[no] = "corredor"
            return True
        return False

    def tem_caminho_para_saida(self, origem):
        """BFS simples: True se de `origem` ainda dá para chegar a alguma saída."""
        visitados = {origem}
        fila = deque([origem])
        while fila:
            atual = fila.popleft()
            if self.tipo[atual] == "saida":
                return True
            for viz, _ in self.vizinhos(atual):
                if viz not in visitados:
                    visitados.add(viz)
                    fila.append(viz)
        return False

    def detecta(self, origem, alvo, alcance=4):
        """True se `alvo` está a até `alcance` passos de `origem`, sem atravessar
        portas fechadas. Serve para um drone perceber um intruso (ou o contrário)."""
        if origem == alvo:
            return True
        visitados = {origem}
        fronteira = [origem]
        for _ in range(alcance):
            proxima = []
            for atual in fronteira:
                for viz, _ in self.vizinhos(atual):
                    if viz == alvo:
                        return True
                    if viz not in visitados:
                        visitados.add(viz)
                        proxima.append(viz)
            fronteira = proxima
        return False

    # ------------------------------------------------------------------
    # Dinâmica do edifício
    # ------------------------------------------------------------------

    def avancar_tick(self, intrusos=(), drones=()):
        """Avança um tick do mundo e devolve a lista de eventos que aconteceram.

        intrusos: posições atuais dos intrusos (todos têm de continuar com saída)
        drones:   posições atuais dos drones (lugares ocupados nunca fecham)
        """
        self.tick += 1
        eventos = []
        ocupados = set(intrusos) | set(drones)

        for no, estava_aberto in list(self.aberto.items()):
            tipo = self.tipo[no]
            # o sorteio vem antes dos testes para a sequência de mudanças
            # não depender de onde os agentes estão (bom para as experiências)
            sorteio = self.rng.random()
            if sorteio >= self.prob[tipo] or no in ocupados:
                continue
            self.aberto[no] = not estava_aberto
            if estava_aberto and not all(self.tem_caminho_para_saida(i) for i in intrusos):
                self.aberto[no] = True  # fechar deixaria um intruso sem saída: desfaz
                continue
            eventos.append(f"{tipo} {no} {'abriu' if self.aberto[no] else 'fechou'}")

        for no, ativa in list(self.recarga_ativa.items()):
            if self.rng.random() < self.prob_recarga:
                self.recarga_ativa[no] = not ativa
                estado = "ficou indisponível" if ativa else "voltou a funcionar"
                eventos.append(f"recarga {no} {estado}")

        return eventos

    def desenhar(self, drones=(), intrusos=()):
        """Devolve o estado atual do mapa como texto, com D para drones e I para intrusos."""
        grade = [[PAREDE] * self.largura for _ in range(self.altura)]
        for (x, y), tipo in self.tipo.items():
            if tipo == "porta":
                simbolo = "p" if self.aberto[(x, y)] else "P"
            elif tipo == "barreira":
                simbolo = "x" if self.aberto[(x, y)] else "X"
            elif tipo == "recarga":
                simbolo = "R" if self.recarga_ativa[(x, y)] else "r"
            else:
                simbolo = {"corredor": ".", "bem": "B", "saida": "S"}[tipo]
            grade[y][x] = simbolo
        for (x, y) in intrusos:
            grade[y][x] = "I"
        for (x, y) in drones:
            grade[y][x] = "D"
        return "\n".join("".join(linha) for linha in grade)


def carregar_mapa(caminho, **opcoes):
    """Cria um Mundo a partir de um arquivo .txt com o desenho do mapa."""
    with open(caminho, encoding="utf-8") as arquivo:
        return Mundo(arquivo.read(), **opcoes)


MAPA_EXEMPLO = """
#####################
#S....p.....#...BX..#
#.###.#####p#.#####.#
#.#...#...#...#...#.#
#.#.###.#.#####.#.#.#
#..XR...#...x...#..S#
###.#####.###x#####p#
#B..p.......#.....R.#
#####################
"""

MAPA_GRANDE = """
#########################################
#S#.........#..........R..#...#........S#
#p#.#.#.#####.#.#######.#.#.#.###.#.###.#
#.....#........r....#...#.#.#.....#...#.#
#.#.#p#.###p#######.#.#.#.#.###.#####.#.#
#...#.....#.......#.#.#...#...#.......#.#
#x#.###.#.#.#####.#.#.#.#.###.#.#######.#
#.#.....#.........#.#.#.......#.#.p.....#
#.###########.#.#####.#########.#.#####.#
#.....x....B#...#.....#..B#...#.#.#...#.#
#.#.###.#######.#.#.###.###.#.#.#.#.#.#.#
#.......x.....#...#...#.....#...#.#.#.#.#
###########.#.###.#.#.#.#p#######.#.###.#
#....R........#...#R....#.........#.p...#
#.#.#p###.#x###.#.#.#####.###.#.#.#####x#
#.#.#.#...#...#p#.#.#...#.#.#.........#B#
#p#.#.#####.#.#.#.#.#.#.#.#.###p#####.###
#.#...#.....#...#.#.#.#.#.p..B#.....#...#
#.#.###.#########.#.#.#.#######.###.###.#
#S...........x.B#...............#...p...#
#########################################
"""


if __name__ == "__main__":
    # Demonstração: um intruso parado num bem e um drone parado numa recarga,
    # só para ver portas, barreiras e recargas mudando a cada tick.
    ticks = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    mundo = Mundo(MAPA_EXEMPLO, seed=4, prob_porta=0.2, prob_barreira=0.1, prob_recarga=0.05)
    intrusos = [(16, 1)]
    drones = [(4, 5)]

    print("Tick 0")
    print(mundo.desenhar(drones, intrusos))
    print()
    for _ in range(ticks):
        eventos = mundo.avancar_tick(intrusos, drones)
        print(f"Tick {mundo.tick}: {', '.join(eventos) or 'nada mudou'}")
        print(mundo.desenhar(drones, intrusos))
        print()
