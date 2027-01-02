"""
Parte A do trabalho de IA: o ciclo da simulação completa (edifício + drones + intrusos).

Junta as três partes:
    mundo.py     o edifício (parte A)
    procura.py   os algoritmos de procura que os drones usam (parte B)
    intrusos.py  os perfis dos intrusos (parte C)
    mapas.py     os cenários

O que acontece em cada tick, nesta ordem
----------------------------------------
    1. O edifício muda (portas, barreiras, recargas e novos intrusos).
    2. Os drones decidem e movem-se.
    3. Os intrusos decidem e movem-se.

Um intruso é capturado quando fica no mesmo lugar que um drone. A simulação
termina quando não há mais intrusos no edifício (nem por entrar) ou quando se
chega ao número máximo de ticks do cenário.

Como criar uma estratégia de drones (parte B)
---------------------------------------------
Fazer uma classe com o método `decidir(sim)`, que devolve um dicionário com a
ação de cada drone. A classe PerseguicaoDireta, mais abaixo, é um exemplo.

    class MinhaEstrategia:
        nome = "cooperativa"
        def decidir(self, sim):
            return {drone.id: ... for drone in sim.drones}

    Ações de um drone:
        [lugar1, lugar2, ...]   andar por este caminho (o que a procura devolve).
                                Em cada tick o drone anda só o que a velocidade permite.
        []                      esperar
        RECARREGAR              encher a bateria (só numa recarga disponível)

    A estratégia só pode usar sim.intrusos_visiveis(), que são os intrusos que
    algum drone está vendo. Usar sim.intrusos seria ver através das paredes.
    Cada drone tem um dicionário `memoria` para guardar o caminho, o alvo, etc.

Como correr experiências (parte C)
----------------------------------
    from simulador import Simulador, PerseguicaoDireta

    resultado = Simulador("5", PerseguicaoDireta(), seed=1).correr()

    # mudar um número do cenário ou a frota, para testar uma hipótese
    Simulador("5", PerseguicaoDireta(), seed=1, prob_porta=0.4).correr()
    Simulador("5", PerseguicaoDireta(), seed=1, frota=["normal"] * 5).correr()

    `resultado` é um dicionário com a taxa de captura, o custo, os bens roubados, etc.
    Com a mesma seed, a simulação repete-se igual.

Demonstração
------------
    python simulador.py 5          mostra o cenário 5 no terminal (de 1 a 6)
    python simulador.py 5 3        o mesmo cenário com a seed 3
    python simulador.py teste      50 simulações de cada cenário, só com os resultados
"""

import os
import random
import sys
import time

from intrusos import criar_intruso_por_spec
from mapas import CENARIOS, CENARIOS_GRANDES
from mundo import Mundo
from procura import manhattan, procura_ae

TODOS_CENARIOS = {**CENARIOS, **CENARIOS_GRANDES}

RECARREGAR = "recarregar"

# Um drone parado gasta só esta parte do seu custo operacional por tick.
CUSTO_PARADO = 0.2

# velocidade: lugares por tick; consumo: bateria gasta por lugar percorrido;
# custo: custo operacional por tick em movimento
TIPOS_DRONE = {
    "normal": {"velocidade": 1, "bateria_max": 120, "consumo": 1, "custo": 1.0},
    "rapido": {"velocidade": 2, "bateria_max": 80, "consumo": 1, "custo": 3.0},
}


class Drone:
    def __init__(self, id, posicao, tipo="normal"):
        dados = TIPOS_DRONE[tipo]
        self.id = id
        self.posicao = posicao
        self.tipo = tipo
        self.velocidade = dados["velocidade"]
        self.bateria_max = dados["bateria_max"]
        self.consumo = dados["consumo"]
        self.custo = dados["custo"]
        self.bateria = self.bateria_max
        self.custo_total = 0.0   # quanto este drone já gastou
        self.distancia = 0       # quantos lugares já percorreu
        self.memoria = {}


class Simulador:
    def __init__(self, cenario, estrategia, seed=None, frota=None, entradas_aleatorias=True, **mudancas):
        """
        cenario:    chave do mapas.py ("1" a "6") ou um cenário feito com cenario_gerado(...)
        estrategia: objeto com o método decidir(sim)
        seed:       com a mesma seed, a simulação repete-se igual
        frota:      tipo de cada drone, ex.: ["rapido", "normal", "normal"]. Sem isto, há um
                    drone em cada posição do cenário, sendo o primeiro rápido. Se houver
                    mais drones do que posições, as posições repetem-se.
        mudancas:   números do cenário a trocar, ex.: prob_porta=0.4, max_ticks=100
        """
        dados = dict(TODOS_CENARIOS[cenario] if isinstance(cenario, str) else cenario)
        for nome in mudancas:
            if nome not in dados and nome not in ("prob_novo_intruso", "alcance_drones"):
                raise ValueError(f"O cenário não tem o número {nome!r}")
        dados.update(mudancas)
        self.cenario = dados
        self.estrategia = estrategia
        self.max_ticks = dados["max_ticks"]
        self.rng = random.Random(None if seed is None else f"{seed}-drones")
        self.eventos = []        # o que aconteceu no último tick
        self.saiu_em = {}        # id do intruso -> tick da captura ou da fuga

        self.mundo = Mundo(
            dados["mapa"], seed=seed,
            prob_porta=dados["prob_porta"],
            prob_barreira=dados["prob_barreira"],
            prob_recarga=dados["prob_recarga"],
            prob_novo_intruso=dados.get("prob_novo_intruso", 0.0),
            alcance_deteccao=dados.get("alcance_drones", 4))

        partidas = dados["drones"]
        if frota is None:
            frota = ["rapido"] + ["normal"] * (len(partidas) - 1)
        self.drones = [Drone(i, partidas[i % len(partidas)], tipo)
                       for i, tipo in enumerate(frota)]
        self.intrusos = [criar_intruso_por_spec(spec) for spec in dados["intrusos"]]
        if entradas_aleatorias:
            self._sortear_entradas_iniciais()

    def _candidatas_entrada(self):
        """Corredores na periferia do mapa, seguros e com rota de fuga."""
        mundo = self.mundo
        pos_drones = {d.posicao for d in self.drones}
        base = list(mundo.entradas)
        borda = [
            (x, y)
            for (x, y), tipo in mundo.tipo.items()
            if tipo == "corredor"
            and (x in (1, mundo.largura - 2) or y in (1, mundo.altura - 2))
        ]
        candidatas = list(dict.fromkeys(base + borda))

        seguras = [
            no for no in candidatas
            if no not in pos_drones
            and mundo.passavel(no)
            and mundo.tem_caminho_para_saida(no)
            and not any(mundo.detecta(d, no) for d in pos_drones)
        ]
        return seguras or [
            no for no in candidatas
            if no not in pos_drones and mundo.passavel(no) and mundo.tem_caminho_para_saida(no)
        ]

    def _sortear_entradas_iniciais(self):
        candidatas = self._candidatas_entrada()
        if not candidatas:
            return
        rng = self.mundo.rng_intrusos
        usadas = set()
        for intruso in self.intrusos:
            disponiveis = [c for c in candidatas if c not in usadas] or candidatas
            escolhida = rng.choice(disponiveis)
            intruso.posicao = escolhida
            usadas.add(escolhida)

    # ------------------------------------------------------------------
    # O que os drones podem ver
    # ------------------------------------------------------------------

    def intrusos_ativos(self):
        return [i for i in self.intrusos if i.estado == "ativo"]

    def intrusos_visiveis(self):
        """Intrusos que pelo menos um drone está vendo. Os drones partilham o que veem."""
        return [i for i in self.intrusos_ativos()
                if any(self.mundo.detecta(d.posicao, i.posicao) for d in self.drones)]

    # ------------------------------------------------------------------
    # O ciclo
    # ------------------------------------------------------------------

    def terminou(self):
        no_jogo = any(i.estado in ("ativo", "aguardando") for i in self.intrusos)
        return not no_jogo or self.mundo.tick >= self.max_ticks

    def passo(self):
        """Avança um tick completo da simulação."""
        mundo = self.mundo

        # 1) o edifício muda. Quem ainda vai entrar também conta, para nunca
        #    entrar num lugar que ficou sem caminho até uma saída.
        no_jogo = [i.posicao for i in self.intrusos if i.estado in ("ativo", "aguardando")]
        self.eventos = mundo.avancar_tick(intrusos=no_jogo,
                                          drones=[d.posicao for d in self.drones])
        for posicao in mundo.novos_intrusos:
            self._novo_intruso(posicao)

        # 2) os drones decidem todos juntos e depois movem-se
        acoes = self.estrategia.decidir(self)
        for drone in self.drones:
            self._executar_drone(drone, acoes.get(drone.id, []))

        # 3) os intrusos decidem e movem-se (as regras deles estão no intrusos.py)
        posicoes = [d.posicao for d in self.drones]
        for intruso in self.intrusos:
            self.eventos += intruso.executar_tick(mundo, posicoes, tick_atual=mundo.tick)
            self._registar_saida(intruso)

    def correr(self, ao_fim_de_cada_tick=None):
        """Corre a simulação até ao fim e devolve o resultado."""
        while not self.terminou():
            self.passo()
            if ao_fim_de_cada_tick:
                ao_fim_de_cada_tick(self)
        return self.resultado()

    def resultado(self):
        """Resumo da simulação num dicionário (uma linha da tabela de experiências)."""
        entraram = [i for i in self.intrusos if i.estado != "aguardando"]
        capturados = [i for i in entraram if i.estado == "capturado"]
        fugiram = [i for i in entraram if i.estado == "fugiu"]
        tempos = [self.saiu_em[i.id] - i.tick_entrada for i in capturados]
        return {
            "cenario": self.cenario["nome"],
            "estrategia": self.estrategia.nome,
            "drones": len(self.drones),
            "intrusos": len(entraram),
            "capturados": len(capturados),
            "fugiram": len(fugiram),
            "taxa_captura": len(capturados) / len(entraram) if entraram else 0.0,
            "tempo_medio_captura": sum(tempos) / len(tempos) if tempos else None,
            "bens_roubados": sum(i.bens_recolhidos for i in fugiram),
            "custo_total": round(sum(d.custo_total for d in self.drones), 2),
            "distancia_total": sum(d.distancia for d in self.drones),
            "ticks": self.mundo.tick,
        }

    def desenhar(self):
        return self.mundo.desenhar(drones=[d.posicao for d in self.drones],
                                   intrusos=[i.posicao for i in self.intrusos_ativos()])

    # ------------------------------------------------------------------
    # Regras (uso interno)
    # ------------------------------------------------------------------

    def _novo_intruso(self, posicao):
        """Cria um intruso que apareceu a meio da missão, com os perfis do cenário à vez."""
        iniciais = self.cenario["intrusos"]
        modelo = dict(iniciais[len(self.intrusos) % len(iniciais)])
        modelo["id"] = f"I{len(self.intrusos) + 1}-{modelo['perfil'].capitalize()}"
        modelo["pos"] = posicao
        modelo.pop("tick_entrada", None)
        intruso = criar_intruso_por_spec(modelo)
        intruso.tick_entrada = self.mundo.tick
        self.intrusos.append(intruso)

    def _executar_drone(self, drone, acao):
        andou = 0
        if acao == RECARREGAR:
            if self.mundo.recarga_ativa.get(drone.posicao):
                drone.bateria = drone.bateria_max
        else:
            # a procura devolve o caminho com o lugar atual no início
            caminho = acao[1:] if acao and acao[0] == drone.posicao else acao
            for destino in caminho[:drone.velocidade]:
                if destino not in [v for v, _ in self.mundo.arestas[drone.posicao]]:
                    raise ValueError(f"Caminho inválido: {destino} não fica ao lado de {drone.posicao}")
                if not self.mundo.passavel(destino) or drone.bateria < drone.consumo:
                    break
                drone.posicao = destino
                drone.bateria -= drone.consumo
                andou += 1
                self._capturar(drone)
        # a parte do tick em que o drone andou custa o valor inteiro;
        # a parte em que ficou parado (ou recarregando) custa menos
        em_movimento = andou / drone.velocidade
        drone.custo_total += drone.custo * (em_movimento + (1 - em_movimento) * CUSTO_PARADO)
        drone.distancia += andou

    def _capturar(self, drone):
        for intruso in self.intrusos_ativos():
            if intruso.posicao == drone.posicao:
                intruso.estado = "capturado"
                self.eventos.append(f"{intruso.id} foi capturado em {drone.posicao}")
                self._registar_saida(intruso)

    def _registar_saida(self, intruso):
        if intruso.estado in ("capturado", "fugiu") and intruso.id not in self.saiu_em:
            self.saiu_em[intruso.id] = self.mundo.tick


# ----------------------------------------------------------------------
# Estratégia simples, para servir de comparação
# ----------------------------------------------------------------------

class PerseguicaoDireta:
    """Cada drone vai com A* atrás do intruso visível mais próximo, sem combinar
    nada com os outros. Se não vê ninguém, vai até um lugar ao acaso.

    O caminho é calculado de novo em todos os ticks, por isso já conta com as
    portas que mudaram e com o movimento do intruso."""
    nome = "perseguição direta"

    def decidir(self, sim):
        alvos = [i.posicao for i in sim.intrusos_visiveis()]
        return {drone.id: self._decidir_um(sim, drone, alvos) for drone in sim.drones}

    def _decidir_um(self, sim, drone, alvos):
        # bateria no limite para chegar à recarga mais próxima: vai recarregar
        recarga = self._mais_perto(sim.mundo, drone.posicao, sim.mundo.recargas_disponiveis())
        if recarga and drone.bateria <= (len(recarga) + 10) * drone.consumo:
            return RECARREGAR if len(recarga) == 1 else recarga

        caminho = self._mais_perto(sim.mundo, drone.posicao, alvos)
        if caminho:
            return caminho

        destino = drone.memoria.get("destino")
        caminho = self._mais_perto(sim.mundo, drone.posicao, [destino]) if destino else None
        if not caminho or len(caminho) == 1:
            destino = drone.memoria["destino"] = sim.rng.choice(list(sim.mundo.tipo))
            caminho = self._mais_perto(sim.mundo, drone.posicao, [destino])
        return caminho or []

    @staticmethod
    def _mais_perto(mundo, inicio, destinos):
        """Caminho mais curto até um dos destinos, ou None se não dá para chegar a nenhum."""
        achados = [procura_ae(mundo, inicio, destino, manhattan) for destino in destinos]
        achados = [a for a in achados if a is not None]
        return min(achados, key=lambda a: a[1])[0] if achados else None


# ----------------------------------------------------------------------
# Demonstração
# ----------------------------------------------------------------------

def mostrar_no_terminal(sim, pausa=0.15):
    os.system("cls" if os.name == "nt" else "clear")
    print(f"{sim.cenario['nome']}, tick {sim.mundo.tick}")
    print(sim.desenhar())
    print()
    print("\n".join(sim.eventos) or "nada mudou")
    time.sleep(pausa)


def testar_cenarios(vezes=50):
    print(f"Estratégia: perseguição direta. Média de {vezes} simulações por cenário.\n")
    print(f"{'cenário':<30}{'captura':>8}{'bens roubados':>15}{'custo':>8}{'ticks':>7}")
    for chave, cenario in TODOS_CENARIOS.items():
        resultados = [Simulador(chave, PerseguicaoDireta(), seed=seed).correr()
                      for seed in range(vezes)]

        def soma(campo):
            return sum(r[campo] for r in resultados)

        print(f"{cenario['nome']:<30}{soma('capturados') / soma('intrusos'):>8.0%}"
              f"{soma('bens_roubados') / vezes:>15.2f}{soma('custo_total') / vezes:>8.1f}"
              f"{soma('ticks') / vezes:>7.1f}")


if __name__ == "__main__":
    opcao = sys.argv[1] if len(sys.argv) > 1 else "5"
    if opcao == "teste":
        testar_cenarios()
    elif opcao in TODOS_CENARIOS:
        arg_seed = sys.argv[2] if len(sys.argv) > 2 else "1"
        seed = None if arg_seed == "aleatorio" else int(arg_seed)
        final = Simulador(opcao, PerseguicaoDireta(), seed=seed).correr(mostrar_no_terminal)
        for campo, valor in final.items():
            print(f"{campo}: {valor}")
    else:
        print("Use um cenário de 1 a 6 ou a palavra teste. Ex.: python simulador.py 5")
