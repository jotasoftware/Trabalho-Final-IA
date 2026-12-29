"""
Versão visual do Mundo com grade numerada nas bordas (x, y) começando em 0.
Não altera o mundo.py original: apenas herda dele e melhora o método desenhar().
"""

from mundo import Mundo, MAPA_EXEMPLO, PAREDE


class MundoComGrade(Mundo):
    def desenhar(self, drones=(), intrusos=()):
        """Devolve o mapa com eixos x (colunas) e y (linhas) numerados a partir de 0."""
        # Monta a grade interna exatamente como no Mundo original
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

        # Monta o cabeçalho com os números das colunas (x)
        cabecalho_x = "   x " + "".join(f"{x:>3}" for x in range(self.largura))
        separador = "    +" + "-" * (3 * self.largura)

        linhas_formatadas = [cabecalho_x, separador]
        for y, linha in enumerate(grade):
            celulas = "".join(f"{simbolo:>3}" for simbolo in linha)
            linhas_formatadas.append(f"{y:>3} |{celulas}")

        return "\n".join(linhas_formatadas)


if __name__ == "__main__":
    m = MundoComGrade(MAPA_EXEMPLO, seed=1)
    print(m.desenhar(drones=[(5, 1)], intrusos=[(9, 3), (11, 7)]))