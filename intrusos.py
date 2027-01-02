"""
Parte C do trabalho de IA: Agentes Intrusos e os seus perfis de comportamento.

Ligação com a matéria das aulas:
- Procura não informada (BFS) -> para encontrar o bem ou a saída mais próxima em passos reais.
- Procura informada (A*) -> para planeamento de rotas com custo de risco/segurança.
- Regras de Produção ("se condição então ação") -> tomada de decisão do Perfil Oportunista.
- Procura em Contextos Competitivos (Minimax com Profundidade Limite + Função de Avaliação) ->
  para evasão de curto alcance no Perfil Evasivo.
- Memória Temporal + Análise Topológica -> no Perfil Cauteloso.
"""

from collections import deque
import heapq
import random

from mapas import CENARIOS, CENARIOS_GRANDES
from mundo import Mundo


# ==============================================================================
# 1. FUNÇÕES DE PROCURA NO GRAFO DO MUNDO
# ==============================================================================

def distancia_manhattan(a, b):
    """Heurística admissível para grelha 4-direções (custo mínimo por passo = 1)."""
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def reconstruir_caminho(origem, destino):
    """Reconstrói a lista de nós [inicio, ..., destino] a partir do dicionário de pais."""
    caminho = []
    atual = destino
    while atual is not None:
        caminho.append(atual)
        atual = origem[atual]
    caminho.reverse()
    return caminho


def bfs_caminho(mundo, inicio, objetivos):
    """
    Procura em Largura (BFS) até qualquer nó presente em `objetivos`.
    Útil para encontrar o bem ('B') ou a saída ('S') realmente mais próxima
    considerando paredes e portas fechadas neste tick.
    """
    objetivos_set = set(objetivos)
    if not objetivos_set:
        return None
    if inicio in objetivos_set:
        return [inicio]

    fila = deque([inicio])
    origem = {inicio: None}

    while fila:
        atual = fila.popleft()
        for viz, _ in mundo.vizinhos(atual):
            if viz not in origem:
                origem[viz] = atual
                if viz in objetivos_set:
                    return reconstruir_caminho(origem, viz)
                fila.append(viz)

    return None


def astar_com_custo(mundo, inicio, objetivo, custo_extra_fn=None):
    """
    Algoritmo A* adaptado ao grafo dinâmico do `mundo.py`.
    `custo_extra_fn(no)` permite adicionar penalizações (ex.: risco perto de drones).
    Devolve `(caminho, custo_total)` ou `None` se não houver caminho.
    """
    if inicio == objetivo:
        return [inicio], 0.0

    contador = 0
    abertos = [(0.0, contador, inicio)]
    g = {inicio: 0.0}
    origem = {inicio: None}
    fechados = set()

    while abertos:
        _, _, atual = heapq.heappop(abertos)

        if atual in fechados:
            continue
        if atual == objetivo:
            return reconstruir_caminho(origem, objetivo), g[atual]

        fechados.add(atual)

        for viz, custo_base in mundo.vizinhos(atual):
            extra = custo_extra_fn(viz) if custo_extra_fn else 0.0
            novo_g = g[atual] + custo_base + extra

            if viz not in g or novo_g < g[viz]:
                g[viz] = novo_g
                origem[viz] = atual
                h = distancia_manhattan(viz, objetivo)
                f = novo_g + h
                contador += 1
                heapq.heappush(abertos, (f, contador, viz))

    return None


# ==============================================================================
# 2. MINIMAX COM PROFUNDIDADE LIMITE (para evasão de curto alcance)
# ==============================================================================

def avaliar_estado_evasao(mundo, pos_i, todos_drones, objetivo):
    """
    Função de Avaliação (Utilidade) usada quando atingimos a profundidade limite.
    Quanto MAIOR o valor, melhor para o intruso (MAX).
    """
    dist_drone = min(distancia_manhattan(pos_i, d) for d in todos_drones)
    dist_obj = distancia_manhattan(pos_i, objetivo) if objetivo else 0
    grau_liberdade = len(mundo.vizinhos(pos_i))  # evita becos sem saída

    return (10.0 * dist_drone) - (2.0 * dist_obj) + (1.5 * grau_liberdade)


def minimax_evasao(mundo, pos_i, pos_d, outros_drones, objetivo, profundidade, maximizando):
    """
    Minimax adaptado (MAX = Intruso quer afastar-se dos drones e seguir o waypoint;
    MIN = Drone mais próximo quer reduzir distância e capturar o intruso).
    Devolve (melhor_valor, melhor_proxima_posicao_intruso).
    """
    if pos_i == pos_d or pos_i in outros_drones:
        return -10000.0, pos_i
    if mundo.tipo.get(pos_i) == "saida":
        return 5000.0 + profundidade * 10.0, pos_i
    if profundidade == 0:
        todos_drones = [pos_d] + list(outros_drones)
        return avaliar_estado_evasao(mundo, pos_i, todos_drones, objetivo), pos_i

    if maximizando:
        melhor_valor = float("-inf")
        melhor_pos = pos_i
        candidatos = [viz for viz, _ in mundo.vizinhos(pos_i)] + [pos_i]
        for prox_i in candidatos:
            valor, _ = minimax_evasao(
                mundo, prox_i, pos_d, outros_drones, objetivo, profundidade - 1, False
            )
            if valor > melhor_valor:
                melhor_valor = valor
                melhor_pos = prox_i
        return melhor_valor, melhor_pos
    else:
        pior_valor = float("inf")
        candidatos_d = [viz for viz, _ in mundo.vizinhos(pos_d)] + [pos_d]
        for prox_d in candidatos_d:
            valor, _ = minimax_evasao(
                mundo, pos_i, prox_d, outros_drones, objetivo, profundidade - 1, True
            )
            if valor < pior_valor:
                pior_valor = valor
        return pior_valor, pos_i


# ==============================================================================
# 3. CLASSE BASE E PERFIS DE INTRUSOS
# ==============================================================================

class Intruso:
    """Classe base para todos os perfis de intrusos."""

    def __init__(self, id_intruso, posicao_inicial, velocidade=1, alcance=4, tick_entrada=0):
        self.id = id_intruso
        self.posicao = posicao_inicial
        self.ultima_posicao = None
        self.velocidade = velocidade
        self.alcance = alcance
        self.tick_entrada = tick_entrada
        self.bens_recolhidos = 0
        self.estado = "aguardando" if tick_entrada > 0 else "ativo"
        self.caminho = []

    def detectar_drones(self, mundo, posicoes_drones):
        """Perceção parcial: devolve apenas os drones dentro do alcance de visão."""
        visiveis = []
        for pos_d in posicoes_drones:
            if mundo.detecta(self.posicao, pos_d, alcance=self.alcance):
                visiveis.append(pos_d)
        return visiveis

    def decidir_acao(self, mundo, drones_visiveis):
        """Deve ser implementado por cada perfil específico."""
        raise NotImplementedError("Cada perfil deve implementar decidir_acao.")

    def executar_tick(self, mundo, posicoes_drones, tick_atual=0):
        """
        Executa um instante (tick) do intruso, respeitando a sua velocidade.
        Retorna uma lista de eventos/ações realizadas neste tick.
        """
        eventos_entrada = []
        if self.estado == "aguardando":
            if tick_atual >= self.tick_entrada:
                self.estado = "ativo"
                eventos_entrada.append(f"{self.id} entrou no edifício em {self.posicao}")
            else:
                return []

        if self.estado != "ativo":
            return []

        if not mundo.passavel(self.posicao):
            raise ValueError(
                f"Posição inválida/parede {self.posicao} para {self.id}. "
                "Lembre-se que x e y começam em 0!"
            )

        if self.posicao in posicoes_drones:
            self.estado = "capturado"
            return eventos_entrada + [f"{self.id} capturado em {self.posicao}"]

        eventos = eventos_entrada
        for _ in range(self.velocidade):
            if self.estado != "ativo":
                break

            drones_visiveis = self.detectar_drones(mundo, posicoes_drones)
            acao, alvo = self.decidir_acao(mundo, drones_visiveis)

            if acao == "fugir":
                self.estado = "fugiu"
                eventos.append(f"{self.id} fugiu por {self.posicao} com {self.bens_recolhidos} bem(ns)")
                break
            elif acao == "recolher":
                if mundo.recolher_bem(self.posicao):
                    self.bens_recolhidos += 1
                    eventos.append(f"{self.id} recolheu bem em {self.posicao}")
                break  # recolher consome o resto do tick
            elif acao == "mover":
                self.ultima_posicao = self.posicao
                self.posicao = alvo
                eventos.append(f"{self.id} moveu para {alvo}")
                if self.posicao in posicoes_drones:
                    self.estado = "capturado"
                    eventos.append(f"{self.id} foi capturado em {self.posicao}")
                    break
            else:  # "esperar"
                eventos.append(f"{self.id} esperou em {self.posicao}")
                break

        return eventos


class IntrusoOportunista(Intruso):
    """
    PERFIL 1 — Oportunista ("Pega e Foge"):
    Usa Regras de Produção + BFS.
    Quer pegar rapidamente `meta_bens` (ex.: 1 bem) e fugir logo para a saída mais próxima.
    Se detetar um drone, aborta a recolha e foge imediatamente.
    """

    def __init__(self, id_intruso, posicao_inicial, velocidade=1, alcance=4, meta_bens=1, tick_entrada=0):
        super().__init__(id_intruso, posicao_inicial, velocidade, alcance, tick_entrada)
        self.meta_bens = meta_bens
        self.perfil = "oportunista"

    def decidir_acao(self, mundo, drones_visiveis):
        if mundo.tipo.get(self.posicao) == "saida":
            return ("fugir", self.posicao)

        if (
            mundo.tipo.get(self.posicao) == "bem"
            and self.bens_recolhidos < self.meta_bens
            and not drones_visiveis
        ):
            return ("recolher", self.posicao)

        bens = mundo.lugares("bem")
        saidas = mundo.lugares("saida")

        if drones_visiveis or self.bens_recolhidos >= self.meta_bens or not bens:
            caminho = bfs_caminho(mundo, self.posicao, saidas)
        else:
            caminho = bfs_caminho(mundo, self.posicao, bens)
            if caminho is None:
                caminho = bfs_caminho(mundo, self.posicao, saidas)

        if caminho and len(caminho) > 1:
            self.caminho = caminho
            return ("mover", caminho[1])

        return ("esperar", self.posicao)


class IntrusoEvasivo(Intruso):
    """
    PERFIL 2 — Estratégico / Evasivo ("Maximiza Bens e Contorna Drones"):
    - Sem drones à vista: usa A* para ir recolhendo bens pelo edifício.
    - Com drones à vista:
        * Se ainda não tem bens e o drone está a >= 3 passos, contorna via A* com custo de risco.
        * Se o drone está perto (<= 3 passos) ou já tem bens para fugir, usa A* de risco
          para definir um waypoint seguro no corredor + Minimax (profundidade 3) para desviar.
    """

    def __init__(self, id_intruso, posicao_inicial, velocidade=1, alcance=5, tick_entrada=0):
        super().__init__(id_intruso, posicao_inicial, velocidade, alcance, tick_entrada)
        self.perfil = "evasivo"

    def _melhor_rota(self, mundo, destinos, custo_fn):
        """Escolhe o destino com menor custo real usando A*."""
        melhor_cam = None
        melhor_custo = float("inf")
        for dest in destinos:
            res = astar_com_custo(mundo, self.posicao, dest, custo_extra_fn=custo_fn)
            if res is not None:
                cam, custo = res
                if custo < melhor_custo:
                    melhor_custo = custo
                    melhor_cam = cam
        return melhor_cam

    def decidir_acao(self, mundo, drones_visiveis):
        # 1. Se chegou à saída, foge
        if mundo.tipo.get(self.posicao) == "saida":
            return ("fugir", self.posicao)

        # 2. Se está num bem e não há drone colado (<= 1 passo), recolhe
        drone_muito_perto = any(distancia_manhattan(self.posicao, d) <= 1 for d in drones_visiveis)
        if mundo.tipo.get(self.posicao) == "bem" and not drone_muito_perto:
            return ("recolher", self.posicao)

        bens = mundo.lugares("bem")
        saidas = mundo.lugares("saida")

        # 3. Se detetou drones -> calcula rota segura com A* e aplica Minimax se perto
        if drones_visiveis:
            dist_min = min(distancia_manhattan(self.posicao, d) for d in drones_visiveis)

            def custo_risco(no):
                custo = 0.0
                for d in drones_visiveis:
                    dist_d = distancia_manhattan(no, d)
                    if dist_d <= 5:
                        custo += 20.0 / (dist_d + 0.5)
                t = mundo.tipo.get(no)
                if t == "porta":
                    custo += 0.5
                elif t == "barreira":
                    custo += 0.3
                if no == self.ultima_posicao:
                    custo += 1.5  # reduz oscilações em ping-pong
                return custo

            # Se ainda não roubou nada e o drone não está colado, tenta contornar para um bem
            caminho_evasao = None
            if self.bens_recolhidos == 0 and dist_min >= 3 and bens:
                bens_ordenados = sorted(bens, key=lambda b: distancia_manhattan(self.posicao, b))[:3]
                caminho_evasao = self._melhor_rota(mundo, bens_ordenados, custo_risco)

            if caminho_evasao is None:
                caminho_evasao = self._melhor_rota(mundo, saidas, custo_risco)

            # Ativa Minimax usando um waypoint real no corredor (evita bater em paredes de labirinto)
            if dist_min <= 3 and caminho_evasao:
                drone_mais_proximo = min(
                    drones_visiveis, key=lambda d: distancia_manhattan(self.posicao, d)
                )
                outros = [d for d in drones_visiveis if d != drone_mais_proximo]
                waypoint = caminho_evasao[min(3, len(caminho_evasao) - 1)]

                _, prox_pos = minimax_evasao(
                    mundo,
                    self.posicao,
                    drone_mais_proximo,
                    outros,
                    waypoint,
                    profundidade=3,
                    maximizando=True,
                )
                if prox_pos != self.posicao and mundo.passavel(prox_pos):
                    return ("mover", prox_pos)

            if caminho_evasao and len(caminho_evasao) > 1:
                self.caminho = caminho_evasao
                return ("mover", caminho_evasao[1])

            return ("esperar", self.posicao)

        # 4. Sem drones à vista -> tenta apanhar o bem mais próximo com A*
        def custo_cautela(no):
            t = mundo.tipo.get(no)
            if t == "porta":
                return 0.5
            if t == "barreira":
                return 0.3
            return 0.0

        caminho_bem = bfs_caminho(mundo, self.posicao, bens)
        if caminho_bem:
            bem_alvo = caminho_bem[-1]
            res = astar_com_custo(mundo, self.posicao, bem_alvo, custo_extra_fn=custo_cautela)
            if res and len(res[0]) > 1:
                self.caminho = res[0]
                return ("mover", res[0][1])

        caminho_saida = bfs_caminho(mundo, self.posicao, saidas)
        if caminho_saida and len(caminho_saida) > 1:
            return ("mover", caminho_saida[1])

        return ("esperar", self.posicao)


class IntrusoCauteloso(Intruso):
    """
    PERFIL 3 — Cauteloso ("Memória + Rotas Seguras"):
    - Lembra-se durante alguns ticks das posições onde viu drones (memória temporal).
    - Usa A* evitando portas/barreiras instáveis, becos estreitos e zonas onde viu drones.
    - Só foge imediatamente se já tiver bens OU se houver perigo próximo (<= 2 passos);
      caso contrário tenta alcançar um bem por uma rota segura.
    """

    def __init__(self, id_intruso, posicao_inicial, velocidade=1, alcance=5, duracao_memoria=6, tick_entrada=0):
        super().__init__(id_intruso, posicao_inicial, velocidade, alcance, tick_entrada)
        self.perfil = "cauteloso"
        self.duracao_memoria = duracao_memoria
        self.memoria_drones = {}  # {posicao_drone: ticks_restantes}

    def _atualizar_memoria(self, drones_visiveis):
        nova_memoria = {}
        for pos, ttl in self.memoria_drones.items():
            if ttl > 1:
                nova_memoria[pos] = ttl - 1
        for pos_d in drones_visiveis:
            nova_memoria[pos_d] = self.duracao_memoria
        self.memoria_drones = nova_memoria

    def _melhor_rota_segura(self, mundo, destinos, custo_fn):
        """Escolhe o destino com menor custo real de risco/segurança."""
        melhor_cam = None
        melhor_custo = float("inf")
        for dest in destinos:
            res = astar_com_custo(mundo, self.posicao, dest, custo_extra_fn=custo_fn)
            if res is not None:
                cam, custo = res
                if custo < melhor_custo:
                    melhor_custo = custo
                    melhor_cam = cam
        return melhor_cam

    def decidir_acao(self, mundo, drones_visiveis):
        self._atualizar_memoria(drones_visiveis)
        ameacas = list(set(drones_visiveis) | set(self.memoria_drones.keys()))

        # 1. Se está numa saída, foge
        if mundo.tipo.get(self.posicao) == "saida":
            return ("fugir", self.posicao)

        # 2. Se está num bem e não há drone visível muito perto, recolhe
        perigo_imediato = any(distancia_manhattan(self.posicao, d) <= 2 for d in drones_visiveis)
        if mundo.tipo.get(self.posicao) == "bem" and not perigo_imediato:
            return ("recolher", self.posicao)

        def custo_seguro(no):
            custo = 0.0
            tipo_no = mundo.tipo.get(no)
            if tipo_no == "porta":
                custo += 2.0
            elif tipo_no == "barreira":
                custo += 1.5
            if len(mundo.vizinhos(no)) <= 1:
                custo += 4.0  # evita becos sem saída
            if no == self.ultima_posicao:
                custo += 1.0  # evita ping-pong

            for pos_a in ameacas:
                d = distancia_manhattan(no, pos_a)
                if d <= 4:
                    custo += 15.0 / (d + 0.5)
            return custo

        bens = mundo.lugares("bem")
        saidas = mundo.lugares("saida")

        # 3. Foge para a saída mais segura se já tem bens + drone à vista, ou perigo imediato, ou sem bens
        deve_fugir = (
            not bens
            or perigo_imediato
            or (drones_visiveis and self.bens_recolhidos >= 1)
        )
        if deve_fugir:
            cam_saida = self._melhor_rota_segura(mundo, saidas, custo_seguro)
            if cam_saida and len(cam_saida) > 1:
                self.caminho = cam_saida
                return ("mover", cam_saida[1])

        # 4. Tenta ir para o bem mais seguro entre os 3 mais próximos
        if bens:
            bens_candidatos = sorted(bens, key=lambda b: distancia_manhattan(self.posicao, b))[:3]
            cam_bem = self._melhor_rota_segura(mundo, bens_candidatos, custo_seguro)
            if cam_bem and len(cam_bem) > 1:
                self.caminho = cam_bem
                return ("mover", cam_bem[1])

        # Fallback: qualquer caminho para saída
        cam_fuga = bfs_caminho(mundo, self.posicao, saidas)
        if cam_fuga and len(cam_fuga) > 1:
            return ("mover", cam_fuga[1])

        return ("esperar", self.posicao)


# ==============================================================================
# 4. MENU INTERATIVO DE TESTE (APENAS INTRUSOS, SEM LÓGICA DE DRONES)
# ==============================================================================

def criar_intruso_por_spec(spec):
    """Cria a instância certa de intruso a partir do dicionário do cenário."""
    perfil = spec["perfil"]
    comum = {
        "id_intruso": spec["id"],
        "posicao_inicial": spec["pos"],
        "velocidade": spec.get("velocidade", 1),
        "alcance": spec.get("alcance", 4),
        "tick_entrada": spec.get("tick_entrada", 0),
    }
    if perfil == "oportunista":
        return IntrusoOportunista(**comum, meta_bens=spec.get("meta_bens", 1))
    elif perfil == "evasivo":
        return IntrusoEvasivo(**comum)
    elif perfil == "cauteloso":
        return IntrusoCauteloso(**comum, duracao_memoria=spec.get("duracao_memoria", 6))
    raise ValueError(f"Perfil desconhecido: {perfil}")


def escolher_cenario():
    """Mostra o menu no terminal e devolve (config, passo_a_passo, seed)."""
    todos = {**CENARIOS, **CENARIOS_GRANDES}
    print("\n" + "=" * 58)
    print("  SIMULADOR DE TESTE - PARTE C (PERFIS DE INTRUSOS)")
    print("=" * 58)
    for chave, cfg in todos.items():
        print(f"  [{chave}] {cfg['nome']}")
        print(f"      {cfg['descricao']}")
    print("  [0] Sair")
    print("=" * 58)

    while True:
        escolha = input("Escolha o cenário (1-6) [Enter = 2]: ").strip()
        if escolha == "":
            escolha = "2"
        if escolha == "0":
            return None, False, None
        if escolha in todos:
            seed_txt = input("Seed (número, ou Enter para aleatória): ").strip()
            seed = int(seed_txt) if seed_txt else random.randint(1, 9999)
            modo = input("Modo: [1] Tudo seguido  [2] Passo a passo (Enter) [Enter = 1]: ").strip()
            return todos[escolha], (modo == "2"), seed
        print("Opção inválida. Digite 1 a 6, ou 0.")


def correr_teste_cenario(cfg, passo_a_passo=False, seed=None):
    mundo = Mundo(
        cfg["mapa"],
        seed=seed,
        prob_porta=cfg["prob_porta"],
        prob_barreira=cfg["prob_barreira"],
        prob_recarga=cfg["prob_recarga"],
        prob_novo_intruso=cfg.get("prob_novo_intruso", 0.0),
    )
    drones_pos = list(cfg["drones"])  # drones parados nas posições iniciais (apenas teste)
    intrusos = [criar_intruso_por_spec(spec) for spec in cfg["intrusos"]]

    print(f"\n>>> Cenário: {cfg['nome']} | seed={seed} <<<")
    print("=== Tick 0 ===")
    ativos = [i.posicao for i in intrusos if i.estado == "ativo"]
    print(mundo.desenhar(drones=drones_pos, intrusos=ativos))

    for tick in range(1, cfg["max_ticks"] + 1):
        ha_pendentes = any(i.estado in ("ativo", "aguardando") for i in intrusos)
        if not ha_pendentes:
            print(f"\nMissão encerrada no tick {tick - 1}!")
            break

        if passo_a_passo:
            input("\n[Prima Enter para avançar 1 tick...]")

        logs = []
        for intruso in intrusos:
            logs.extend(intruso.executar_tick(mundo, drones_pos, tick_atual=tick))

        ativos_depois = [i.posicao for i in intrusos if i.estado == "ativo"]
        eventos_mundo = mundo.avancar_tick(intrusos=ativos_depois, drones=drones_pos)

        print(f"\n=== Tick {mundo.tick} ===")
        for log in logs:
            print("  [Agente]", log)
        if eventos_mundo:
            print("  [Mundo]", ", ".join(eventos_mundo))
        print(mundo.desenhar(drones=drones_pos, intrusos=ativos_depois))

    print("\n=== Resumo Final ===")
    for i in intrusos:
        print(f"  {i.id} ({i.perfil}): estado={i.estado}, bens={i.bens_recolhidos}")


if __name__ == "__main__":
    while True:
        cfg, passo_a_passo, seed = escolher_cenario()
        if cfg is None:
            print("A sair...")
            break
        correr_teste_cenario(cfg, passo_a_passo=passo_a_passo, seed=seed)