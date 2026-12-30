"""
Parte A do trabalho de IA: o mundo (edifício), a dinâmica das portas e o
gerador automático de mapas.

Como funciona
-------------
O edifício é desenhado em texto, um caractere por célula. Cada célula que não
é parede vira um nó do grafo, identificado pela sua posição (x, y). Células
vizinhas (cima, baixo, esquerda e direita) ficam ligadas por uma aresta de
custo 1.

A cada tick, portas e barreiras podem abrir ou fechar,
estações de recarga podem sair de serviço ou voltar, e podem aparecer novos
intrusos nas entradas. Uma porta ou barreira só fecha se todos os intrusos
continuarem com caminho até uma saída, porque o enunciado diz que existe
sempre uma rota de fuga. Lugares ocupados por agentes nunca fecham.

Legenda do mapa (vale para o arquivo do mapa e para o desenho)
---------------------------------------------------------------
    #      parede
    .      corredor
    p / P  porta aberta / fechada
    x / X  barreira desligada (deixa passar) / ligada (bloqueia)
    R / r  estação de recarga disponível / indisponível
    B      bem que os intrusos querem roubar
    S      saída
    E      entrada: corredor onde os intrusos aparecem
    D      no arquivo do mapa: corredor onde um drone começa
    D, I   no desenho: drone e intruso

Uso rápido (para as partes B e C)
---------------------------------
    from mundo import Mundo, MAPA_EXEMPLO, gerar_mapa

    mundo = Mundo(MAPA_EXEMPLO, seed=1)
    mundo.vizinhos((1, 1))       # [((2, 1), 1), ((1, 2), 1)], ou seja, (vizinho, custo)
    mundo.lugares("saida")       # [(1, 1), (19, 5)]
    mundo.distancia_reta(a, b)   # útil para as heurísticas do A*
    mundo.detecta(drone, intruso, alcance=4)
    eventos = mundo.avancar_tick(intrusos=[...], drones=[...])
    print(mundo.desenhar(drones=[...], intrusos=[...]))

    texto = gerar_mapa(largura=41, altura=21, seed=3)   # mapa aleatório
    mundo = Mundo(texto, seed=3)
    mundo.partidas_drones        # lugares marcados com D no mapa
    mundo.entradas               # lugares marcados com E no mapa

Os cenários ficam no mapas.py e o ciclo da simulação no simulador.py.

Demonstração
------------
    python mundo.py              mapa de exemplo, 8 ticks
    python mundo.py 20           outro número de ticks
    python mundo.py 20 gerado    mapa criado pelo gerador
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
    "D": "corredor",  # lugar onde um drone começa (é um corredor normal)
    "p": "porta", "P": "porta",
    "x": "barreira", "X": "barreira",
    "R": "recarga", "r": "recarga",
    "B": "bem",
    "S": "saida",
    "E": "corredor",  # lugar onde os intrusos aparecem (é um corredor normal)
}

# direita, esquerda, baixo, cima
MOVIMENTOS = ((1, 0), (-1, 0), (0, 1), (0, -1))


class Mundo:
    def __init__(self, mapa, seed=None, prob_porta=0.1, prob_barreira=0.05,
                 prob_recarga=0.02, prob_novo_intruso=0.0, alcance_deteccao=4):
        """
        mapa:              texto com o desenho do edifício (ver legenda no topo)
        seed:              com a mesma seed, o mundo muda sempre da mesma forma
        prob_porta:        chance de cada porta mudar de estado em cada tick
        prob_barreira:     chance de cada barreira mudar de estado em cada tick
        prob_recarga:      chance de cada recarga sair de serviço ou voltar em cada tick
        prob_novo_intruso: chance de aparecer um intruso novo numa entrada em cada tick
        alcance_deteccao:  a quantos passos um drone consegue ver um intruso
        """
        self.rng = random.Random(seed)
        # os novos intrusos têm sorteio próprio, para não mexerem na sequência das portas
        self.rng_intrusos = random.Random(None if seed is None else f"{seed}-intrusos")
        self.prob = {"porta": prob_porta, "barreira": prob_barreira}
        self.prob_recarga = prob_recarga
        self.prob_novo_intruso = prob_novo_intruso
        self.alcance_deteccao = alcance_deteccao
        self.tick = 0
        self.novos_intrusos = []   # intrusos que apareceram no último tick

        self.tipo = {}             # (x, y) -> "corredor", "porta", "bem", ...
        self.aberto = {}           # portas e barreiras: (x, y) -> True se deixa passar
        self.recarga_ativa = {}    # recargas: (x, y) -> True se está funcionando
        self.partidas_drones = []  # lugares onde os drones começam (símbolo D)
        self.entradas = []         # lugares onde os intrusos aparecem (símbolo E)
        self.arestas = {}          # (x, y) -> [(vizinho, custo), ...] sem olhar portas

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
                elif simbolo == "D":
                    self.partidas_drones.append(no)
                elif simbolo == "E":
                    self.entradas.append(no)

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

    def detecta(self, origem, alvo, alcance=None):
        """True se `alvo` está a até `alcance` passos de `origem`, sem atravessar
        portas fechadas. Sem `alcance`, usa o alcance dos drones deste mundo.
        Serve para um drone perceber um intruso (ou o contrário)."""
        if alcance is None:
            alcance = self.alcance_deteccao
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

        Se aparecer um intruso novo, a posição dele fica em self.novos_intrusos.
        Quem chama esta função deve criar esse intruso e passá-lo na lista de
        intrusos a partir do tick seguinte.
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

        # um intruso novo só aparece numa entrada livre que tenha caminho até uma saída
        self.novos_intrusos = []
        if self.entradas and self.rng_intrusos.random() < self.prob_novo_intruso:
            livres = [e for e in self.entradas
                      if e not in ocupados and self.tem_caminho_para_saida(e)]
            if livres:
                posicao = self.rng_intrusos.choice(livres)
                self.novos_intrusos.append(posicao)
                eventos.append(f"novo intruso em {posicao}")

        return eventos

    def desenhar(self, drones=(), intrusos=()):
        """Devolve o estado atual do mapa como texto, com D para drones e I para intrusos."""
        grade = [[PAREDE] * self.largura for _ in range(self.altura)]
        fixos = {"corredor": ".", "bem": "B", "saida": "S"}
        for (x, y), tipo in self.tipo.items():
            if tipo == "porta":
                simbolo = "p" if self.aberto[(x, y)] else "P"
            elif tipo == "barreira":
                simbolo = "x" if self.aberto[(x, y)] else "X"
            elif tipo == "recarga":
                simbolo = "R" if self.recarga_ativa[(x, y)] else "r"
            else:
                simbolo = "E" if (x, y) in self.entradas else fixos[tipo]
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


# ----------------------------------------------------------------------
# Gerador automático de mapas
# ----------------------------------------------------------------------

def gerar_mapa(largura=31, altura=15, portas=6, barreiras=2, bens=3, recargas=2,
               saidas=2, entradas=2, drones=3, ciclos=0.15, seed=None):
    """Cria um labirinto aleatório e devolve o desenho em texto (ver legenda).

    1. Cava um labirinto sem ciclos (só um caminho entre quaisquer dois lugares).
    2. Derruba uma parte das paredes internas (`ciclos`, de 0 a 1) para criar
       caminhos alternativos. Sem isso, fechar uma porta cortaria o único caminho.
    3. Coloca portas e barreiras em pontos de passagem (corredor reto entre
       duas paredes), sem duas muito próximas.
    4. Coloca saídas e entradas junto às paredes de fora e espalha o resto
       (bens, recargas e drones) o mais longe possível do que já foi colocado.

    Com a mesma seed, o mapa sai sempre igual. As dimensões são acertadas
    para números ímpares, que o labirinto precisa.
    """
    rng = random.Random(seed)
    largura += 1 - largura % 2
    altura += 1 - altura % 2
    grade = [[PAREDE] * largura for _ in range(altura)]

    # 1) labirinto sem ciclos, cavado com uma busca em profundidade aleatória
    grade[1][1] = "."
    pilha = [(1, 1)]
    while pilha:
        x, y = pilha[-1]
        opcoes = [(x + dx, y + dy) for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2))
                  if 0 < x + dx < largura - 1 and 0 < y + dy < altura - 1
                  and grade[y + dy][x + dx] == PAREDE]
        if not opcoes:
            pilha.pop()
            continue
        nx, ny = rng.choice(opcoes)
        grade[(y + ny) // 2][(x + nx) // 2] = "."  # derruba a parede do meio
        grade[ny][nx] = "."
        pilha.append((nx, ny))

    def livre(x, y):
        return grade[y][x] != PAREDE

    def passagem(x, y):
        """Livre dos dois lados opostos e parede nos outros dois."""
        horizontal = livre(x - 1, y) and livre(x + 1, y) and not livre(x, y - 1) and not livre(x, y + 1)
        vertical = livre(x, y - 1) and livre(x, y + 1) and not livre(x - 1, y) and not livre(x + 1, y)
        return horizontal or vertical

    # 2) caminhos alternativos: derruba paredes que separam dois corredores
    internas = [(x, y) for y in range(1, altura - 1) for x in range(1, largura - 1)
                if grade[y][x] == PAREDE and passagem(x, y)]
    rng.shuffle(internas)
    for x, y in internas[:round(len(internas) * ciclos)]:
        grade[y][x] = "."

    # 3) portas e barreiras em pontos de passagem, sem duas muito próximas
    corredores = [(x, y) for y in range(altura) for x in range(largura) if grade[y][x] == "."]
    rng.shuffle(corredores)
    bloqueios = []
    for x, y in corredores:
        if len(bloqueios) == portas + barreiras:
            break
        perto = any(abs(x - bx) + abs(y - by) <= 2 for bx, by in bloqueios)
        if passagem(x, y) and not perto:
            bloqueios.append((x, y))
    for i, (x, y) in enumerate(bloqueios):
        grade[y][x] = "p" if i < portas else "x"

    # 4) o resto, espalhado: cada item vai para o lugar livre mais longe
    #    dos itens de referência e dos outros itens do mesmo tipo
    livres = [c for c in corredores if c not in bloqueios]
    junto_a_borda = [(x, y) for x, y in livres
                     if x in (1, largura - 2) or y in (1, altura - 2)]

    def espalhar(candidatos, quantidade, simbolo, longe_de):
        escolhidos = []
        for _ in range(quantidade):
            opcoes = [(x, y) for x, y in candidatos if grade[y][x] == "."]
            if not opcoes:
                break
            referencias = longe_de + escolhidos
            melhor = max(opcoes, key=lambda c: min(
                (abs(c[0] - r[0]) + abs(c[1] - r[1]) for r in referencias), default=0)
                + rng.random())
            grade[melhor[1]][melhor[0]] = simbolo
            escolhidos.append(melhor)
        return escolhidos

    pos_saidas = espalhar(junto_a_borda, saidas, "S", [])
    pos_entradas = espalhar(junto_a_borda, entradas, "E", pos_saidas)  # longe das saídas
    pos_bens = espalhar(livres, bens, "B", pos_saidas + pos_entradas)  # bem para dentro
    pos_recargas = espalhar(livres, recargas, "R", pos_saidas + pos_entradas + pos_bens)
    espalhar(livres, drones, "D", pos_saidas + pos_entradas + pos_bens + pos_recargas)
    return "\n".join("".join(linha) for linha in grade)


# ----------------------------------------------------------------------
# Mapas (os cenários com drones e intrusos estão no mapas.py)
# ----------------------------------------------------------------------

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
    mapa = gerar_mapa(seed=7) if "gerado" in sys.argv else MAPA_EXEMPLO
    mundo = Mundo(mapa, seed=4, prob_porta=0.2, prob_barreira=0.1, prob_recarga=0.05)
    intrusos = mundo.entradas[:1] or [(16, 1)]
    drones = mundo.partidas_drones or [(4, 5)]

    print("Tick 0")
    print(mundo.desenhar(drones, intrusos))
    print()
    for _ in range(ticks):
        eventos = mundo.avancar_tick(intrusos, drones)
        print(f"Tick {mundo.tick}: {', '.join(eventos) or 'nada mudou'}")
        print(mundo.desenhar(drones, intrusos))
        print()
