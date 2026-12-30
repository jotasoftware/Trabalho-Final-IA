"""
Cenários de teste e avaliação (Fácil, Médio, Difícil e Extremo) para o simulador.
Pode ser usado tanto para testar a Parte C (intrusos) como o sistema completo (drones + intrusos).
"""

from mundo import Mundo, MAPA_EXEMPLO, gerar_mapa

MAPA_FACIL = """
###############
#S...p...B...R#
#.###.###.###.#
#.#.........#.#
#...#.###.#...#
#B..p.....x..S#
###############
"""

MAPA_DIFICIL = """
#########################
#S....p.....#.....p....S#
#.###.#####.#.###.#####.#
#.#B..#...p...#...#...B.#
#.#.###.#.###.#.#.#.###.#
#...R...#..x..#...R.....#
###.###.#.###.###.###.###
#...#...p.....#...p...#.#
#.#.#.#####.###.#####.#.#
#B..x.......r.......x..S#
#########################
"""

MAPA_CAOS = """
#######################
#S..P.....p.#...B..p.S#
#.###.###.#.#.#####.#.#
#B..x.#...#...x...#...#
#.#.#.#.#####.###.#.###
#...R...p...X...r.#...#
#.#####.#.###.###.#.#.#
#...p...#..B........B.#
#######################
"""

CENARIOS = {
    "1": {
        "nome": "Fácil — Armazém Pequeno",
        "descricao": "Mapa pequeno, 1 intruso oportunista, 1 drone, poucas portas.",
        "mapa": MAPA_FACIL,
        "prob_porta": 0.05,
        "prob_barreira": 0.02,
        "prob_recarga": 0.01,
        "max_ticks": 25,
        "drones": [(13, 1)],
        "intrusos": [
            {"id": "I1-Oportunista", "perfil": "oportunista", "pos": (7, 3), "velocidade": 1, "alcance": 4, "meta_bens": 1},
        ],
    },
    "2": {
        "nome": "Médio — Complexo Padrão",
        "descricao": "MAPA_EXEMPLO com dinâmica moderada, 2 intrusos (Oportunista e Evasivo).",
        "mapa": MAPA_EXEMPLO,
        "prob_porta": 0.15,
        "prob_barreira": 0.05,
        "prob_recarga": 0.02,
        "max_ticks": 30,
        "drones": [(4, 5)],
        "intrusos": [
            {"id": "I1-Oportunista", "perfil": "oportunista", "pos": (9, 3), "velocidade": 1, "alcance": 4, "meta_bens": 1},
            {"id": "I2-Evasivo", "perfil": "evasivo", "pos": (11, 7), "velocidade": 1, "alcance": 5},
        ],
    },
    "3": {
        "nome": "Difícil — Armazém Grande",
        "descricao": "3 saídas, 4 bens, 2 drones, todos os 3 perfis (com 1 entrada a meio da missão).",
        "mapa": MAPA_DIFICIL,
        "prob_porta": 0.20,
        "prob_barreira": 0.10,
        "prob_recarga": 0.05,
        "max_ticks": 40,
        "drones": [(4, 5), (18, 5)],
        "intrusos": [
            {"id": "I1-Oportunista", "perfil": "oportunista", "pos": (9, 3), "velocidade": 1, "alcance": 4, "meta_bens": 2},
            {"id": "I2-Evasivo", "perfil": "evasivo", "pos": (11, 7), "velocidade": 1, "alcance": 5},
            {"id": "I3-Cauteloso", "perfil": "cauteloso", "pos": (15, 9), "velocidade": 1, "alcance": 5, "tick_entrada": 6},
        ],
    },
    "4": {
        "nome": "Extremo — Cofre Instável",
        "descricao": "Alta dinâmica, portas/barreiras fechadas de início, intruso ágil (vel=2) e reforço tardio.",
        "mapa": MAPA_CAOS,
        "prob_porta": 0.30,
        "prob_barreira": 0.15,
        "prob_recarga": 0.10,
        "max_ticks": 40,
        "drones": [(4, 5), (13, 5)],
        "intrusos": [
            {"id": "I1-Agil", "perfil": "oportunista", "pos": (7, 3), "velocidade": 2, "alcance": 4, "meta_bens": 2},
            {"id": "I2-Evasivo", "perfil": "evasivo", "pos": (12, 7), "velocidade": 1, "alcance": 5},
            {"id": "I3-Cauteloso", "perfil": "cauteloso", "pos": (19, 3), "velocidade": 1, "alcance": 5, "tick_entrada": 8},
        ],
    },
}


# ----------------------------------------------------------------------
# Cenários grandes (parte A), feitos com o gerador de mapas do mundo.py.
# Nestes mapas, D marca onde os drones começam e E as entradas dos intrusos.
# ----------------------------------------------------------------------

# Criado com gerar_mapa(31, 15, portas=6, barreiras=2, bens=3, recargas=2, saidas=2,
#                     entradas=2, drones=3, ciclos=0.15, seed=11) e guardado aqui
# para não mudar se alguém mexer no gerador.
MAPA_LABIRINTO = """
###############################
#S......D...#.....R.........#E#
#.###.#####...#######.#.#.#.#.#
#p#...#.p...#...#...#.#...#...#
#.#.###.#.#######.#.#####.###.#
#.#...#.....B.p...#.#.....#...#
#.###D#############x#.#B###.###
#.....#.....#....D..#.........#
#.##..#.#.###.###.###.#.###.#p#
#.......#..x..#.#.....#...#...#
#####.#.#.##.##.#.#####.#.#####
#.......#.R...#...#...#.#..p..#
#.##.##p#.###.#####.#.#######.#
#...E.....#.......S.#........B#
###############################
"""

# Criado com gerar_mapa(41, 21, portas=12, barreiras=4, bens=5, recargas=3, saidas=3,
#                     entradas=3, drones=4, ciclos=0.2, seed=12) e guardado aqui.
MAPA_LABIRINTO_GRANDE = """
#########################################
#S#......p..#B....#.....#..Sp......D#...#
#.#.#.#####.#.###p#.#.#.#####.###.#.###.#
#.#.....#.p.#......D#.#...#...#...#.....#
#.....#.#.#####.###.#.###.#.#.#.#####p#.#
#...#x#...#...#.....p...#...#.#...#...#.#
#.###.###.#.#.#.#x###.#####.#.#.#.#.###E#
#...#..B#...#.......#.#.R...#...#.......#
###.###.##.######.###...#.#.#.#######.#.#
#.#...#..p......#B#...#.#.#.p.#.....p.#.#
#.###.#########...#.###.#.#.###B#.#####.#
#.#.p.#.....#...#.#.....#...#...#.....#.#
#.#.###.###R#.###.########.##.###.##.##.#
#...#...#.....#...............#.........#
#E#.#.#.##.#.####.###.#.#.#x###.#.###.###
#.....#.........#...#.#..B..#.....#....D#
#.#####.##.#p##.#.#.#.#####.###.###p#.#.#
#.................#...#...#...#.#.....#.#
#####.##..#####.#.#####.#.#.#D#.###.###.#
#........E......#..R..........#....S..x.#
#########################################
"""


def criar_cenario(nome, descricao, mapa, perfis, prob_porta=0.10, prob_barreira=0.05,
                  prob_recarga=0.02, prob_novo_intruso=0.0, max_ticks=250):
    """Monta um cenário, no mesmo formato dos CENARIOS, a partir de um mapa com D e E.
    `perfis` diz quantos intrusos começam e o perfil de cada um; as entradas são usadas à vez."""
    m = Mundo(mapa)
    return {
        "nome": nome,
        "descricao": descricao,
        "mapa": mapa,
        "prob_porta": prob_porta,
        "prob_barreira": prob_barreira,
        "prob_recarga": prob_recarga,
        "prob_novo_intruso": prob_novo_intruso,
        "max_ticks": max_ticks,
        "drones": list(m.partidas_drones),
        "intrusos": [
            {"id": f"I{i + 1}-{perfil.capitalize()}", "perfil": perfil,
             "pos": m.entradas[i % len(m.entradas)]}
            for i, perfil in enumerate(perfis)
        ],
    }


def cenario_gerado(seed, perfis=("oportunista", "evasivo", "cauteloso"), numeros=None, **mapa):
    """Cria um cenário novo com o gerador de mapas. Com a mesma seed sai sempre igual.
    Ex.: cenario_gerado(3, numeros={"prob_porta": 0.3}, largura=41, altura=21, portas=10)"""
    return criar_cenario(f"Gerado {seed}", "Mapa criado pelo gerador.",
                         gerar_mapa(seed=seed, **mapa), perfis, **(numeros or {}))


CENARIOS_GRANDES = {
    "5": criar_cenario(
        "Labirinto", "31x15, 3 drones, 2 intrusos e, às vezes, um novo a meio da missão.",
        MAPA_LABIRINTO, ["oportunista", "evasivo"],
        prob_porta=0.10, prob_barreira=0.05, prob_recarga=0.02,
        prob_novo_intruso=0.01, max_ticks=250),
    "6": criar_cenario(
        "Labirinto grande", "41x21, 4 drones, 3 intrusos (um de cada perfil) e muitas portas.",
        MAPA_LABIRINTO_GRANDE, ["oportunista", "evasivo", "cauteloso"],
        prob_porta=0.20, prob_barreira=0.10, prob_recarga=0.05,
        prob_novo_intruso=0.02, max_ticks=400),
}


def validar_cenarios():
    """Verifica se todas as posições iniciais nos cenários são válidas e têm saída."""
    for chave, cfg in {**CENARIOS, **CENARIOS_GRANDES}.items():
        m = Mundo(
            cfg["mapa"],
            seed=1,
            prob_porta=cfg["prob_porta"],
            prob_barreira=cfg["prob_barreira"],
            prob_recarga=cfg["prob_recarga"],
        )
        for pos_d in cfg["drones"]:
            assert pos_d in m.tipo, f"Cenário {chave}: drone {pos_d} está fora/parede!"
        for intr in cfg["intrusos"]:
            pos_i = intr["pos"]
            assert m.passavel(pos_i), f"Cenário {chave}: intruso {intr['id']} em {pos_i} não é passável!"
            assert m.tem_caminho_para_saida(pos_i), f"Cenário {chave}: {intr['id']} sem saída!"
    print("Todos os cenários foram validados com sucesso!")


if __name__ == "__main__":
    validar_cenarios()
