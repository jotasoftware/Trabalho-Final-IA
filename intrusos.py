from collections import deque
import heapq

from mundo_grade import MundoComGrade as Mundo
from mapas import CENARIOS

from mundo_grade import MundoComGrade as Mundo, MAPA_EXEMPLO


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
    origem = {inicio: None}  # também serve como conjunto de visitados

    while fila:
        atual = fila.popleft()
        for viz, _ in mundo.vizinhos(atual):
            if viz not in origem:
                origem[viz] = atual
                if viz in objetivos_set:
                    return reconstruir_caminho(origem, viz)
                fila.append(viz)

    return None


def astar_caminho(mundo, inicio, objetivo, custo_extra_fn=None):
    """
    Algoritmo A* adaptado ao grafo dinâmico do `mundo.py`.
    `custo_extra_fn(no)` permite adicionar penalizações (ex.: evitar zonas perto de drones).
    """
    if inicio == objetivo:
        return [inicio]

    contador = 0  # desempate para a fila de prioridade (heapq)
    abertos = [(0, contador, inicio)]
    g = {inicio: 0}
    origem = {inicio: None}
    fechados = set()

    while abertos:
        _, _, atual = heapq.heappop(abertos)

        if atual in fechados:
            continue
        if atual == objetivo:
            return reconstruir_caminho(origem, objetivo)

        fechados.add(atual)

        for viz, custo_base in mundo.vizinhos(atual):
            extra = custo_extra_fn(viz) if custo_extra_fn else 0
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

def avaliar_estado_evasao(mundo, pos_i, pos_d, objetivo):
    """
    Função de Avaliação (Utilidade) usada quando atingimos a profundidade limite.
    Quanto MAIOR o valor, melhor para o intruso (MAX).
    """
    dist_drone = distancia_manhattan(pos_i, pos_d)
    dist_obj = distancia_manhattan(pos_i, objetivo) if objetivo else 0
    grau_liberdade = len(mundo.vizinhos(pos_i))  # evita becos sem saída (1 vizinho)

    return (10.0 * dist_drone) - (2.0 * dist_obj) + (1.5 * grau_liberdade)


def minimax_evasao(mundo, pos_i, pos_d, objetivo, profundidade, maximizando):
    """
    Minimax adaptado (MAX = Intruso quer sobreviver e aproximar-se do objetivo;
    MIN = Drone quer reduzir distância e capturar o intruso).
    Devolve (melhor_valor, melhor_proxima_posicao_intruso).
    """
    if pos_i == pos_d:
        return -10000.0, pos_i
    if mundo.tipo.get(pos_i) == "saida":
        return 5000.0 + profundidade * 10.0, pos_i
    if profundidade == 0:
        return avaliar_estado_evasao(mundo, pos_i, pos_d, objetivo), pos_i

    if maximizando:
        melhor_valor = float("-inf")
        melhor_pos = pos_i
        candidatos = [viz for viz, _ in mundo.vizinhos(pos_i)] + [pos_i]
        for prox_i in candidatos:
            valor, _ = minimax_evasao(mundo, prox_i, pos_d, objetivo, profundidade - 1, False)
            if valor > melhor_valor:
                melhor_valor = valor
                melhor_pos = prox_i
        return melhor_valor, melhor_pos
    else:
        pior_valor = float("inf")
        candidatos_d = [viz for viz, _ in mundo.vizinhos(pos_d)] + [pos_d]
        for prox_d in candidatos_d:
            valor, _ = minimax_evasao(mundo, pos_i, prox_d, objetivo, profundidade - 1, True)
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
        self.velocidade = velocidade
        self.alcance = alcance
        self.tick_entrada = tick_entrada
        self.bens_recolhidos = 0
        self.estado = "aguardando" if tick_entrada > 0 else "ativo"  # aguardando, ativo, capturado, fugiu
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
        if self.estado == "aguardando":
            if tick_atual >= self.tick_entrada:
                self.estado = "ativo"
                eventos_entrada = [f"{self.id} entrou no edifício em {self.posicao}"]
            else:
                return []
        else: 
                eventos_entrada = []

        if self.estado != "ativo":
            return []

        if not mundo.passavel(self.posicao):
            raise ValueError(
                f"Posição inválida/parede {self.posicao} para {self.id}. "
                "Lembre-se que x e y começam em 0!"
            )

        if self.posicao in posicoes_drones:
            self.estado = "capturado"
            return [f"{self.id} capturado em {self.posicao}"]

        eventos = []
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
    - Sem drones à vista: usa A* para ir recolhendo o máximo de bens possíveis,
      penalizando ligeiramente portas/barreiras (que podem fechar).
    - Com drones à vista: usa Minimax (profundidade 3) para fugir ativamente do drone
      mais próximo enquanto tenta alcançar uma saída segura.
    """

    def __init__(self, id_intruso, posicao_inicial, velocidade=1, alcance=5, tick_entrada=0):
        super().__init__(id_intruso, posicao_inicial, velocidade, alcance, tick_entrada)
        self.perfil = "evasivo"

    def _escolher_melhor_saida(self, mundo, drones_visiveis):
        """Escolhe a saída mais vantajosa: próxima do intruso e longe dos drones."""
        saidas = mundo.lugares("saida")
        if not saidas:
            return None

        melhor_saida = saidas[0]
        melhor_score = float("-inf")
        for s in saidas:
            dist_i = distancia_manhattan(self.posicao, s)
            dist_d = min((distancia_manhattan(d, s) for d in drones_visiveis), default=10)
            score = dist_d - 1.5 * dist_i
            if score > melhor_score:
                melhor_score = score
                melhor_saida = s
        return melhor_saida

    def decidir_acao(self, mundo, drones_visiveis):
        # 1. Se chegou à saída, foge
        if mundo.tipo.get(self.posicao) == "saida":
            return ("fugir", self.posicao)

        # 2. Se está num bem e o drone não está a 1 passo de distância, recolhe
        drone_muito_perto = any(distancia_manhattan(self.posicao, d) <= 1 for d in drones_visiveis)
        if mundo.tipo.get(self.posicao) == "bem" and not drone_muito_perto:
            return ("recolher", self.posicao)

        # 3. Se detetou drones -> modo EVASÃO com Minimax + rota de fuga
        if drones_visiveis:
            drone_mais_proximo = min(
                drones_visiveis, key=lambda d: distancia_manhattan(self.posicao, d)
            )
            saida_alvo = self._escolher_melhor_saida(mundo, drones_visiveis)
            _, prox_pos = minimax_evasao(
                mundo,
                self.posicao,
                drone_mais_proximo,
                saida_alvo,
                profundidade=3,
                maximizando=True,
            )
            if prox_pos != self.posicao and mundo.passavel(prox_pos):
                return ("mover", prox_pos)

            if saida_alvo:
                def custo_risco(no):
                    d_min = min(distancia_manhattan(no, d) for d in drones_visiveis)
                    return 20.0 / (d_min + 0.5)

                caminho = astar_caminho(mundo, self.posicao, saida_alvo, custo_extra_fn=custo_risco)
                if caminho and len(caminho) > 1:
                    return ("mover", caminho[1])

            return ("esperar", self.posicao)

        # 4. Sem drones à vista -> tenta apanhar mais bens com A*
        bens = mundo.lugares("bem")
        saidas = mundo.lugares("saida")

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
            caminho_astar = astar_caminho(mundo, self.posicao, bem_alvo, custo_extra_fn=custo_cautela)
            if caminho_astar and len(caminho_astar) > 1:
                self.caminho = caminho_astar
                return ("mover", caminho_astar[1])

        caminho_saida = bfs_caminho(mundo, self.posicao, saidas)
        if caminho_saida and len(caminho_saida) > 1:
            return ("mover", caminho_saida[1])

        return ("esperar", self.posicao)


class IntrusoCauteloso(Intruso):
    """
    PERFIL 3 — Cauteloso ("Memória + Rotas Seguras"):
    - Lembra-se durante alguns ticks das posições onde viu drones (memória temporal).
    - Usa A* evitando portas/barreiras instáveis, becos estreitos e zonas onde viu drones.
    - Se já tem pelo menos 1 bem e deteta perigo, prioriza escapar por rotas abertas.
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
                custo += 4.0

            for pos_a in ameacas:
                d = distancia_manhattan(no, pos_a)
                if d <= 4:
                    custo += 15.0 / (d + 0.5)
            return custo

        bens = mundo.lugares("bem")
        saidas = mundo.lugares("saida")

        # 3. Se viu drone agora (ou não há bens), foge para a saída mais segura
        if drones_visiveis or not bens:
            melhor_caminho = None
            melhor_custo = float("inf")
            for s in saidas:
                cam = astar_caminho(mundo, self.posicao, s, custo_extra_fn=custo_seguro)
                if cam and len(cam) < melhor_custo:
                    melhor_custo = len(cam)
                    melhor_caminho = cam
            if melhor_caminho and len(melhor_caminho) > 1:
                return ("mover", melhor_caminho[1])

        # 4. Caso contrário, procura o bem acessível mais seguro
        caminho_bem = bfs_caminho(mundo, self.posicao, bens)
        if caminho_bem:
            bem_alvo = caminho_bem[-1]
            cam_seguro = astar_caminho(mundo, self.posicao, bem_alvo, custo_extra_fn=custo_seguro)
            if cam_seguro and len(cam_seguro) > 1:
                return ("mover", cam_seguro[1])

        # Fallback: qualquer caminho para saída
        cam_fuga = bfs_caminho(mundo, self.posicao, saidas)
        if cam_fuga and len(cam_fuga) > 1:
            return ("mover", cam_fuga[1])

        return ("esperar", self.posicao)


# ==============================================================================
# 4. MENU INTERATIVO E SIMULAÇÃO DE TESTE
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
    """Mostra o menu no terminal e devolve a configuração escolhida."""
    print("\n" + "=" * 56)
    print("  SIMULADOR DE TESTE - PARTE C (PERFIS DE INTRUSOS)")
    print("=" * 56)
    for chave, cfg in CENARIOS.items():
        print(f"  [{chave}] {cfg['nome']}")
        print(f"      {cfg['descricao']}")
    print("  [0] Sair")
    print("=" * 56)

    while True:
        escolha = input("Escolha o cenário (1-4) [Enter = 2]: ").strip()
        if escolha == "":
            escolha = "2"
        if escolha == "0":
            return None, False
        if escolha in CENARIOS:
            modo = input("Modo: [1] Tudo seguido  [2] Passo a passo (Enter) [Enter = 1]: ").strip()
            passo_a_passo = (modo == "2")
            return CENARIOS[escolha], passo_a_passo
        print("Opção inválida. Digite 1, 2, 3, 4 ou 0.")


def correr_teste_cenario(cfg, passo_a_passo=False):
    mundo = Mundo(
        cfg["mapa"],
        seed=42,
        prob_porta=cfg["prob_porta"],
        prob_barreira=cfg["prob_barreira"],
        prob_recarga=cfg["prob_recarga"],
    )
    drones_pos = list(cfg["drones"])
    intrusos = [criar_intruso_por_spec(spec) for spec in cfg["intrusos"]]

    print(f"\n>>> Cenário: {cfg['nome']} <<<")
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

        ativos_antes = [i.posicao for i in intrusos if i.estado == "ativo"]

        # 2. Executa cada intruso
        logs = []
        for intruso in intrusos:
            logs.extend(intruso.executar_tick(mundo, drones_pos, tick_atual=tick))

        # 3. Avança a dinâmica do edifício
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
        cfg, passo_a_passo = escolher_cenario()
        if cfg is None:
            print("A sair...")
            break
        correr_teste_cenario(cfg, passo_a_passo=passo_a_passo)