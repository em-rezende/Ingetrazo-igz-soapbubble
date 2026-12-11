# Soap Bubble (`igz_soapbubble`)

- **Autor:** Ezequiel M. Rezende
- **Data:** 2026-11-21
- **Versão:** 1.0.0
- **Licença:** [GPL-3.0-or-later](https://www.gnu.org/licenses/gpl-3.0.html)
  (mesma do IngeTrazo — ver [LICENSE](https://github.com/ingelibre/ingetrazo/blob/main/LICENSE))

---

O **Soap Bubble** é um plugin de modelagem procedimental e busca de forma (*form-finding*) desenvolvido especialmente para o **IngeTrazo**. Ele permite que arquitetos, engenheiros estruturais e designers 3D gerem superfícies de bolhas de sabão, membranas tensionadas mínimas e estruturas paramétricas diretamente na Janela de Visualização (*Viewport*).

O plugin também conta com a ferramenta **Pressão de Bolha** (*Bubble Pressure*), que infla ou deprime malhas 3D existentes ao longo das normais dos vértices, oferecendo pré-visualização interativa em tempo real na *Viewport*, histórico de desfazer/refazer não destrutivo e suporte a múltiplos idiomas.

---

![Visão geral dos diálogos e superfícies geradas pelo Soap Bubble no IngeTrazo](screenshots/igz_soapbubble.png)

*Visão geral da interface do **Soap Bubble** no **IngeTrazo**, exibindo os diálogos **Create Surface**, **Apply Bubble Pressure** e **Completed** ao lado de superfícies de membrana e bolha geradas na cena 3D.*

---

## Principais Recursos

* **Busca de Forma Procedimental (*Form-Finding*)**:

  * **A partir de Seleção 3D**: Extrai contornos 3D fechados formados por arestas, vértices ou linhas selecionadas na *Viewport*, gerando uma superfície mínima ajustada ao contorno existente.

  * **Predefinições Paramétricas**: Gera domos pneumáticos, paraboloides hiperbólicos ($z = h \cdot u \cdot v$) e superfícies de cela ($z = \frac{h}{2}(u^2 - v^2)$) sob demanda.

* **Pré-visualização Interativa em Tempo Real**:

  * Resposta imediata na *Viewport* ao arrastar o *slider* de pressão centralizado em zero.

  * Indicador visual **Rubber Band** na interface mostrando a magnitude e a direção da deformação (azul para inflar/positivo, laranja para deprimir/negativo).

* **Relaxamento Físico e Suavização**:

  * Algoritmo iterativo de relaxamento Laplaciano 3D para equilibrar a tensão superficial e eliminar artefatos geométricos.

* **Histórico de Viewport Não Destrutivo**:

  * A criação da superfície passa pelo sistema nativo `SnapshotImport` do IngeTrazo.

  * A pressão da bolha é um `Command` próprio (`BubblePressureCommand`), que guarda a posição antiga e a nova de cada vértice movido e as reaplica em `do` / `undo` — um único `Ctrl+Z` devolve a forma, tanto em geometria solta quanto dentro de grupos.

* **Orientação Dinâmica e Agrupamento**:

  * Orientação automática das normais das faces (garantindo que as faces frontais fiquem voltadas para fora/cima).

  * Opção de encapsulamento em entidades do tipo `Group` ou inserção direta na malha solta (*loose mesh*).

* **Suporte a Temas e i18n**:

  * Ícones SVG adaptáveis aos temas claro e escuro da interface.

  * Integração nativa com o sistema de idiomas em tempo de execução do IngeTrazo (`core.i18n.current_language()`).

## Estrutura de Diretórios e Pacotes

```
igz_soapbubble/
├── __init__.py                # Ponto de entrada e registro do plugin
├── core/
│   ├── igz_soapbubble.py      # Lógica computacional, integração com Viewport e histórico
│   └── dialogs.py             # Diálogos Qt (SoapBubbleDialog, BubblePressureDialog, ResultDialog)
├── icons/
│   ├── igz-soapbubble.svg               # Ícone de criação de superfície (Tema Escuro)
│   ├── igz-soapbubble_light.svg         # Ícone de criação de superfície (Tema Claro)
│   ├── igz-soapbubble_pressure.svg      # Ícone de aplicação de pressão (Tema Escuro)
│   └── igz-soapbubble_pressure_light.svg# Ícone de aplicação de pressão (Tema Claro)
└── i18n/
    ├── de.json                # Tradução em Alemão
    ├── es.json                # Tradução em Espanhol
    ├── en.json                # Tradução em Inglês
    ├── fr.json                # Tradução em Francês
    ├── it.json                # Tradução em Italiano
    ├── pt-BR.json             # Tradução em Português do Brasil
    └── zh.json                # Tradução em Chinês

```

## Detalhamento Técnico dos Recursos

### 1. Modos de Geração de Superfície (`_generate_surface_grid`)

O plugin gera uma grade estruturada de quadriláteros UV com dimensões $(n + 1) \times (n + 1)$, onde $n$ representa a quantidade de subdivisões solicitada.

#### A. A partir de Contorno 3D Selecionado (`from_selection`)

1. **Extração do Contorno**: Analisa a seleção ativa na cena para extrair segmentos de reta ou sequências de pontos conectados.

2. **Ordenação e Reamostragem**: Reconstrói um loop 3D contínuo e realiza a reamostragem em $4 \times n$ pontos equidistantes ao longo da borda.

3. **Mapeamento por Remendo de Coons (*Coons Patch*)**: Mapeia os pontos de borda no perímetro da grade $(n+1) \times (n+1)$ e calcula as posições internas iniciais usando interpolação bilinear de Coons:
   

   $$
   P(u, v) = (1-v)C_{top}(u) + v C_{bot}(u) + (1-u)C_{left}(v) + u C_{right}(v) - \text{Bilinear}(u, v)
   $$

4. **Relaxamento Laplaciano**: Suaviza iterativamente os nós internos ao longo de $N$ passos de relaxamento:
   

   $$
   P_{i,j}^{(k+1)} = \frac{1}{4} \left( P_{i-1,j}^{(k)} + P_{i+1,j}^{(k)} + P_{i,j-1}^{(k)} + P_{i,j+1}^{(k)} \right)
   $$

#### B. Bolha Pneumática / Circular (`pneumatic`)

Gera uma membrana circular sobre uma base quadrada com decaimento de altura radial parabólico:

$$
z = h \cdot \max\left(0, 1 - \frac{x^2 + y^2}{r^2}\right)
$$

#### C. Paraboloide Hiperbólico (`hyper_paraboloid`)

Cria uma casca em forma de cela arquitetônica clássica regida por:

$$
z = h \cdot u \cdot v \quad \text{onde } u, v \in [-1, 1]
$$

#### D. Superfície de Cela (`saddle`)

Gera uma superfície de onda harmônica com bordas fixas no perímetro:

$$
z = \frac{h}{2} (u^2 - v^2)
$$

### 2. Pressão de Bolha Interativa e Deformação ao Vivo

O recurso **Aplicar Pressão** permite inflar ou deprimir malhas 3D existentes:

* **Somente a Geometria Selecionada**: A pressão atua apenas no que a ferramenta pode tocar — os grupos da seleção (malha inteira), as faces/arestas da seleção (somente essas faces) e o grupo em edição. Como toda a geometria solta compartilha uma única `scene.loose_mesh`, usar a seleção de faces evita que uma bolha solta arraste o resto da cena; sem seleção (e sem grupo aberto) a ferramenta pede uma seleção em vez de adivinhar.

* **Detecção de Bordas Fixas**: Analisa a contagem de faces por aresta. Arestas conectadas a $\le 1$ face são identificadas como bordas abertas e mantidas fixas no espaço para atuar como cabos de ancoragem estrutural.

* **Acúmulo de Normais**: Calcula as normais unitárias de cada face e as soma nos vértices correspondentes para determinar vetores normais suavizados $\vec{N}_v$.

* **Atenuação por Distância Centroidal**: Os vértices livres internos recebem um deslocamento ponderado proporcional à sua distância $d$ em relação ao centroide da malha:
  

  $$
  w(d) = \max\left(0.25, 1.0 - 0.75 \cdot \left(\frac{d}{d_{max}}\right)^2\right)
  $$

  $$
  \vec{\Delta P}_v = p \cdot w(d) \cdot \vec{N}_v
  $$

  
  onde $p$ representa o valor da pressão aplicada em metros.

* **Slider Centralizado em Zero e Rubber Band**:

  * Intervalo: de $-1000$ a $+1000$ unidades de *slider* (mapeadas de $-10.000\text{ m}$ a $+10.000\text{ m}$).

  * Botão de atalho `0` para zerar instantaneamente a pressão.

  * Barra de visualização `QRubberBand` estilizada que cresce a partir do centro:

    * **Barra azul (`#3b82f6`)**: Inflação positiva para fora.

    * **Barra laranja (`#f97316`)**: Depressão negativa para dentro.

* **Sistema de Pré-visualização ao Vivo**: Calcula os deslocamentos temporários dos vértices durante o arraste do *slider*, aplicando as alterações diretamente na *Viewport*. Se o diálogo for cancelado, a geometria original é restaurada; ao clicar em **OK**, a deformação é consolidada como uma transação atômica.

### 3. Sincronização do Histórico e Desfazer/Refazer

Para garantir total compatibilidade com o histórico de desfazer da *Viewport* do IngeTrazo:

1. A criação da superfície é executada dentro de `SnapshotImport(mutate)`.

2. A pressão da bolha é um `Command` próprio (`BubblePressureCommand`): ele guarda `(malha, vértice, posição_antiga, posição_nova)` de cada vértice movido e atribui essas posições em `do(scene)` / `undo(scene)`.

3. O comando entra na pilha com `viewport.history.execute(...)`, então o `Ctrl+Z` / `Ctrl+Y` do próprio IngeTrazo desfaz e refaz o traço — sem hook nas ações de Desfazer/Refazer e sem mover os vértices duas vezes na geometria solta (onde o `SnapshotImport` já restaura `scene.mesh`) nem ficar de fora nos grupos (que o `SnapshotImport` não registra).

4. As posições são escritas de forma absoluta (`Mesh.place_vertex`), porque desfazer por deltas inversos acumulava erro de *float32*.

### 4. Internacionalização (i18n)

O plugin possui sistema de localização dinâmica:

* O código do idioma é consultado em tempo de execução via `core.i18n.current_language()`.

* Os arquivos `.json` são resolvidos por aliases (ex: `pt_br` $\to$ `pt-BR.json`, `es` $\to$ `es.json`, `it` $\to$ `it.json`).

* Caso uma chave de texto não seja encontrada no arquivo de tradução, o sistema utiliza o texto padrão em inglês definido em `DEFAULT_DIALOG_STRINGS`.

## Referência dos Diálogos

### `SoapBubbleDialog` (Criação de Superfície)

| Parâmetro | Tipo | Padrão | Descrição |
| ----- | ----- | ----- | ----- |
| **Tipo de superfície** | Caixas de Seleção | Auto | Seleciona o modo de geração (`A partir de Contorno 3D`, `Pneumática`, `Paraboloide Hiperbólico`, `Superfície de Cela`). |
| **Raio / Meia-largura** | Double SpinBox | $5.000\text{ m}$ | Dimensão do meio-vão para modos paramétricos ($0.05\text{ m}$ a $10.000\text{ m}$). |
| **Altura / Abulamento** | Double SpinBox | $1.500\text{ m}$ | Deslocamento central máximo ($0\text{ m}$ para contornos planos). |
| **Subdivisões da malha** | SpinBox | $20$ | Resolução da grade ao longo dos eixos U e V ($4$ a $128$). |
| **Passos de relaxamento** | SpinBox | $45$ | Iterações de suavização Laplaciana 3D ($0$ a $300$). |
| **Criar como grupo** | Checkbox | Marcado | Encapsula a malha gerada em uma entidade `Group`. |
| **Inverter normais** | Checkbox | Marcado | Inverte a ordem dos vértices para que a face frontal fique para cima. |

> **Aviso de Alta Densidade**: Configurar subdivisões $> 48$ gera mais de $2.304$ faces quadradas ($4.608$ triângulos). Uma caixa de confirmação será exibida para evitar travamentos acidentais.

### `BubblePressureDialog` (Aplicação de Pressão)

| Parâmetro | Tipo | Padrão | Descrição |
| ----- | ----- | ----- | ----- |
| **Slider de Pressão** | Slider Horizontal | $0.000\text{ m}$ | Controle de deslocamento centralizado em zero ($-10.000\text{ m}$ a $+10.000\text{ m}$). |
| **Botão Zerar** | Botão | `0` | Reseta o *slider* imediatamente para $0.000\text{ m}$. |
| **Passos de relaxamento** | SpinBox | $25$ | Passos de suavização da membrana pós-inflação. |
| **Rubber Band** | Barra Visual | Dinâmico | Indicador colorido ancorado no centro zero. |

## Instalação e Configuração

1. Copie a pasta `igz_soapbubble` para o diretório de plugins do IngeTrazo:

   ```
   %APPDATA%\ingetrazo\plugins\igz_soapbubble\
   ```

2. Abra ou reinicie o **IngeTrazo**.

3. A barra de ferramentas **Soap Bubble** será carregada automaticamente com duas ações:

   * **Criar Superfície de Bolha de Sabão…**

   * **Aplicar Pressão de Bolha…**

## Licença

Este plugin é distribuído sob a licença **GNU General Public License v3.0 ou posterior** (GPL-3.0-or-later). Você pode inspecionar, modificar e redistribuir este código respeitando os termos da licença de código aberto.