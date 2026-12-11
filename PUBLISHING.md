# Publicação — IGZ Soap Bubble no catálogo do IngeTrazo

Guia do que já está pronto neste repositório e do que falta para o plugin
aparecer em <https://ingetrazo.com/extensiones> (o catálogo
`ingelibre/ingetrazo-extensions`), seguindo:

- a documentação oficial de plugins:
  <https://github.com/ingelibre/ingetrazo/blob/main/docs/plugins.md>
- as regras do catálogo: `TEMPLATE.toml`, `README.md` e `tools/catalog.py` de
  <https://github.com/ingelibre/ingetrazo-extensions>

> **Estado em 2026-12-01:** repositório, `main`, tag `v1.0.0` e Release (com o
> ZIP) publicados em
> <https://github.com/em-rezende/Ingetrazo-igz-soapbubble>; a verificação real
> do catálogo (`tools/catalog.py check`) respondeu `All good.`
>
> **Pull request aberto:**
> <https://github.com/ingelibre/ingetrazo-extensions/pull/530> — verificações
> `check`, `automerge` e `pull-request` aprovadas; aguardando a revisão de um
> mantenedor.
>
> **Revisão do PR (2026-12-11):** o mantenedor pediu três ajustes — a pressão
> como `Command` próprio (um único desfazer, sem hook em `Ctrl+Z`/`Ctrl+Y`),
> pressão restrita ao grupo em edição/seleção, e `dialogs` importado só pelo
> nome privado. As correções estão em `main` (commit `bc22367`) e foram
> publicadas como **1.0.1** (tag/Release `v1.0.1`, sha256
> `4fabfe96…5644e2d8`), com a ficha do PR já atualizada (commit `6eb4e0f`);
> o `check` do catálogo passou. Falta apenas a re-revisão do mantenedor.

---

## O que já está pronto

| Item | Caminho | Observação |
| :--- | :--- | :--- |
| Pacote instalável | `dist/igz_soapbubble-1.0.0.zip` | uma pasta `igz_soapbubble/` com `__init__.py`, `core/`, `i18n/`, `icons/` |
| Gerador do pacote | `tools/build_dist.py` | build determinístico (LF, data e permissões fixas) + SHA-256 |
| Ficha do catálogo | `publish/extensions/igz_soapbubble.toml` | já com `id`, `version`, `license`, `download`, `sha256`, `ingetrazo`, `tags`, `name`, `summary` e `description` em es/en/pt |
| Captura para o catálogo | `screenshots/igz_soapbubble.png` | 1200×750, 371 KB (limite do catálogo: 600 KB); já com o nome que o catálogo usa |
| Conferência local | `tools/check_entry.py` | aplica as mesmas regras de `tools/catalog.py` antes do PR |
| Repositório Git | `.git`, `.gitattributes`, `.gitignore` | commit inicial criado e remoto `origin` configurado (sem push) |

O código do plugin continua o mesmo, com **uma** alteração feita a pedido, para
o catálogo: `igz_soapbubble/__init__.py` declara `def setup(app)` (antes era
`setup = _core_mod.setup`), que apenas delega para a implementação em
`core/igz_soapbubble.py` — comportamento idêntico para o IngeTrazo. O ZIP é
gerado a partir disso, sem `__pycache__`/`.pyc` e com finais de linha LF (o
mesmo que o Git guarda), para que o SHA-256 publicado possa ser reconstruído em
qualquer sistema.

---

## 1. Publicar este repositório no GitHub — **feito**

Crie no GitHub o repositório **vazio** (sem README, sem licença):
<https://github.com/new> ▸ nome `Ingetrazo-igz-soapbubble` ▸ **Public**.

O remoto `origin` já está configurado neste clone; falta só o push (usa as
suas credenciais/token e **nada foi enviado**):

```powershell
git remote -v                 # origin → https://github.com/em-rezende/Ingetrazo-igz-soapbubble.git
git push -u origin main
```

Se criar o repositório com outro nome ou conta, troque a URL:

```powershell
git remote set-url origin https://github.com/<conta>/<repositorio>.git
```

O commit inicial já existe (`git log`), com autor local
`Ezequiel M. Rezende <em-rezende@users.noreply.github.com>`. Para usar outro
e-mail público (o global do Git não está configurado nesta máquina):

```powershell
git config user.email "seu@email"
git commit --amend --reset-author --no-edit
```

---

## 2. Gerar o arquivo de distribuição — **feito**

```powershell
python tools/build_dist.py
```

Saída esperada (o SHA-256 é impresso e é o que vai na ficha):

```
Pacote  : ...\dist\igz_soapbubble-1.0.0.zip
Arquivos: 15   Tamanho: 32674 bytes
sha256  : <64 hexadecimais>
```

O ZIP é **reproduzível**: rodar de novo, em outra máquina ou depois de um
`git clone`, produz exatamente os mesmos bytes — e portanto o mesmo SHA-256.

A pasta `dist/` está no `.gitignore`: o pacote **não** vai para o histórico do
repositório, só para a Release (é de lá que o catálogo o baixa).

---

## 3. Criar a tag `v1.0.0` e a Release com o ZIP — **feito**

O catálogo baixa o arquivo de uma URL **com tag** (nunca de `main`), então a
Release é o passo que dá endereço fixo ao pacote.

```powershell
git tag -a v1.0.0 -m "IGZ Soap Bubble 1.0.0"
git push origin v1.0.0
```

1. GitHub ▸ **Releases** ▸ **Draft a new release**.
2. *Choose a tag*: `v1.0.0` (a tag já enviada) ▸ título `1.0.0`.
3. Anexe **`dist/igz_soapbubble-1.0.0.zip`** como *binary asset*.
4. **Publish release**.

A URL de download passa a ser exatamente a que está na ficha:

```
https://github.com/em-rezende/Ingetrazo-igz-soapbubble/releases/download/v1.0.0/igz_soapbubble-1.0.0.zip
```

Confira o hash do que está publicado (deve ser igual ao `sha256` da ficha):

```powershell
certutil -hashfile igz_soapbubble-1.0.0.zip SHA256
```

---

## 4. Conferir a ficha do catálogo — **feito**

```powershell
python tools/check_entry.py
```

Esperado: `OK: igz_soapbubble.toml passa nas regras do catalogo`.

O script confere o que o robô do catálogo confere: campos obrigatórios, `id`
(`^[a-z][a-z0-9_]{1,47}$`), `version`, `license` na lista de licenças livres,
`sha256` de 64 hexadecimais **igual ao do ZIP em `dist/`**, `download` em
`https` apontando para tag (não `main`), `ingetrazo`, 1–4 `tags` da lista fixa,
`es` ou `en` presentes, `summary` até 240 caracteres, captura até 600 KB e o
pacote até 5 MB.

Se algo divergir, ajuste `publish/extensions/igz_soapbubble.toml` (é o único
lugar com versão/hash do catálogo) e rode de novo.

### A verificação real do catálogo (a mesma do robô)

Baixa o ZIP publicado, confere o `sha256` e lê o código com `ast` (sem
executar), exatamente como o CI do catálogo:

```powershell
$tmp = Join-Path $env:TEMP 'ingetrazo-extensions-check'
git clone --depth 1 https://github.com/ingelibre/ingetrazo-extensions $tmp
Copy-Item publish/extensions/igz_soapbubble.toml "$tmp/extensions/"
Copy-Item screenshots/igz_soapbubble.png "$tmp/screenshots/"
python "$tmp/tools/catalog.py" check igz_soapbubble
```

Resultado em 2026-12-01, contra o asset já publicado:

```
Checked 1 entry.
All good.
```



---

## 5. Abrir o pull request no catálogo — **aberto: [#530](https://github.com/ingelibre/ingetrazo-extensions/pull/530)**

1. Faça um **fork** de <https://github.com/ingelibre/ingetrazo-extensions>.
2. No seu fork, envie (pelo navegador, em **Add file ▸ Upload files**, ou por
   Git) exatamente estes dois arquivos, com estes caminhos:

   | Do seu repositório | Para o fork |
   | :--- | :--- |
   | `publish/extensions/igz_soapbubble.toml` | `extensions/igz_soapbubble.toml` |
   | `screenshots/igz_soapbubble.png` | `screenshots/igz_soapbubble.png` |

3. **Não** altere `reviewed.toml` (é só dos mantenedores) e não toque em
   outras fichas.
4. Abra o pull request para `main` com o corpo abaixo (o template do
   repositório pede em inglês/espanhol).

### Corpo do pull request (copie e cole)

```markdown
- [x] One file `extensions/<id>.toml`, copied from `TEMPLATE.toml`
- [x] `download` points at a **tag or commit**, not a branch
- [x] I tested it with the IngeTrazo version in `ingetrazo`
- [x] The licence in `license` is the one in my code
- [x] I did **not** edit `reviewed.toml` (maintainers only)

**What does it do?**

Adds **Soap Bubble** (`igz_soapbubble`), a plugin by Ezequiel M. Rezende
(GPL-3.0-or-later) that brings procedural form-finding to IngeTrazo:

- **Create Soap Bubble Surface…** builds a bubble / minimal-skin surface
  either from a 3D contour selected in the viewport (edges, vertices or
  curves) or from parametric presets (pneumatic dome, hyperbolic paraboloid,
  saddle). The mesh is relaxed with iterative Laplacian smoothing, faces are
  oriented automatically and the result can be created as its own group.
- **Apply Bubble Pressure…** inflates or depresses an existing mesh along its
  vertex normals, with a live preview while the pressure slider is dragged, a
  magnitude/direction indicator and undo/redo integrated into the model
  history (a `Command` that stores the old and new position of every moved
  vertex), so every operation is one undo step. It acts only on what is
  selected — the selected groups, the selected faces/edges, or the group being
  edited — so a loose bubble no longer inflates the other loose surfaces that
  share the same `scene.loose_mesh`.

The plugin is a Python package (`__init__.py` plus `core/`, `i18n/`, `icons/`)
that exposes `setup(app)` and adds its own toolbar; it installs from the single
ZIP referenced by `download` (sha256 in the entry). UI strings are translated
in `i18n/` for de, en, es, fr, it, pt-BR and zh, with English as the fallback,
and the icons follow the light and dark themes.

**Does it use the network, run programs or delete files? Why?**

No. The plugin only works inside IngeTrazo: it reads the current selection, the
scene meshes and its own JSON translation files, and mutates the document
through IngeTrazo's history (`SnapshotImport` for new surfaces,
`Command` for the pressure stroke). It opens no sockets, starts no processes
and never removes files. The only imports are PySide6 and the application's own
`core.history`, `core.i18n`, `core.group` and `core.scene`.

Repository: https://github.com/em-rezende/Ingetrazo-igz-soapbubble

Screenshot: `screenshots/igz_soapbubble.png` (1200×750, 371 KB)
```

Depois do envio:

- o robô confere a ficha em cerca de um minuto (campos, licença, hash,
  `setup(app)`/ferramenta) — ele **lê** o código com `ast`, nunca o executa;
- um mantenedor revisa e faz o merge; a página se atualiza sozinha;
- enquanto ninguém ler o arquivo, a ficha aparece como **«Comunidade»**;
  depois de lida, o mantenedor acrescenta o `sha256` em `reviewed.toml` e ela
  passa a **«Revisada»**.

### Ponto de entrada do pacote (`setup(app)`)

A verificação automática exige um ponto de entrada: uma função `setup(app)` ou
uma subclasse de `Tool`. Sem isso o relatório dela diz «no setup(app)».

`igz_soapbubble/__init__.py` agora declara a função no **próprio arquivo raiz
do pacote** — ela só delega para a implementação em `core/igz_soapbubble.py`:

```python
def setup(app):
    """Registra a barra de ferramentas do Soap Bubble no IngeTrazo."""
    return _core_mod.setup(app)
```

Assim o IngeTrazo carrega o plugin exatamente como antes (o carregador chama
`module.setup(app)`) e o robô do catálogo encontra o ponto de entrada onde ele
procura. `python tools/check_entry.py` confere isso lendo o `__init__.py` do
ZIP com `ast`, igual ao catálogo — que **lê** o código e nunca o executa.

---

## Nova versão

1. Altere `version` em `publish/extensions/igz_soapbubble.toml` e rode
   `python tools/build_dist.py --version <nova>`.
2. Publique o novo ZIP numa Release com a nova tag (ex.: `v1.0.1`).
3. Atualize na ficha `version`, `download` e `sha256` com o que o script
   imprimiu; rode `python tools/check_entry.py`.
4. Abra uma nova PR no catálogo mudando **somente** a sua ficha (e a captura,
   se trocar). Vindo da conta que está em `author_url`, tocando só nela, ela é
   publicada automaticamente como «Comunidade».

O `id` (`igz_soapbubble`) **nunca muda**: é a identidade da extensão no
catálogo e o nome da pasta que o IngeTrazo instala em
`%APPDATA%\ingetrazo\plugins\`.

---

## Checklist da 1.0.1 (revisão do PR) — publicado em 2026-12-11

Correções pedidas pelo mantenedor na revisão do #530:

- [x] Pressão da bolha virou `Command` próprio (`BubblePressureCommand`), com a
      posição antiga e a nova de cada vértice movido em `do` / `undo`; hook em
      `Ctrl+Z` / `Ctrl+Y` e as pilhas de deltas (`_PRESSURE_UNDO_STACK` /
      `_PRESSURE_REDO_STACK`) removidos.
- [x] `_resolve_pressure_targets` usa só o grupo em edição e a seleção: grupos
      selecionados (malha inteira) ou as faces/arestas selecionadas (somente
      elas). Não pega mais o último grupo da cena e não infla a `loose_mesh`
      inteira quando há faces selecionadas; sem seleção pede uma seleção.
- [x] `core/dialogs.py` só é importado como `_igz_soapbubble_core.dialogs`
      (nada de `sys.modules["dialogs"]`).
- [x] `python tools/build_dist.py` → `dist/igz_soapbubble-1.0.1.zip`
      (sha256 `4fabfe96a00e9e464ffbf3ebf9afb5f31cb7eceeb2a61df2b31767305644e2d8`)
      e ficha com `version`, `download` e `sha256` da 1.0.1.
- [x] `python tools/check_entry.py` termina com `OK`.
- [x] Revisão conferida com o validador **real** do catálogo
      (`tools/catalog.py` copiado de `ingelibre/ingetrazo-extensions`, modo
      `--offline`): `Checked 1 entry.` / `All good.`; o ZIP declara
      `setup(app)` e o relatório para o revisor tem **0** notas (sem rede,
      subprocessos, `eval` ou remoção de arquivos).
- [x] Commit `bc22367` em `main` e tag `v1.0.1` no mesmo commit.
- [x] Release `v1.0.1` publicada com `dist/igz_soapbubble-1.0.1.zip`
      (<https://github.com/em-rezende/Ingetrazo-igz-soapbubble/releases/tag/v1.0.1>);
      o asset baixado da Release tem sha256
      `4fabfe96…5644e2d8`, igual ao da ficha. O asset do `v1.0.0` não foi
      substituído.
- [x] Ficha do PR #530 atualizada no fork (commit `6eb4e0f`, branch
      `add-igz_soapbubble`, byte a byte igual a
      `publish/extensions/igz_soapbubble.toml`) e descrição do PR trocada
      por `dist/PR_BODY.md`.
- [x] `tools/catalog.py check igz_soapbubble` **online** (baixa o asset,
      confere o `sha256` e lê o código com `ast`): `Checked 1 entry.` /
      `All good.`; o workflow `check` do PR terminou em `success`.
- [x] Comentário no PR respondendo à revisão:
      <https://github.com/ingelibre/ingetrazo-extensions/pull/530#issuecomment-7637152987>.
- [ ] Re-revisão do mantenedor (a revisão segue `CHANGES_REQUESTED` até ele
      aprovar; não é possível re-solicitar pelo token de contribuidor) e,
      depois, o `sha256` novo em `reviewed.toml`.

---

## Checklist final

- [x] Repositório público criado e `git push` feito.
- [x] `python tools/build_dist.py` rodado; ZIP conferido (15 arquivos, < 5 MB).
- [x] Tag `v1.0.0` criada e Release publicada com o ZIP anexado.
- [x] `sha256` do asset publicado igual ao da ficha (`certutil -hashfile`).
- [x] `python tools/check_entry.py` termina com `OK`.
- [x] `tools/catalog.py check` (o robô do catálogo) termina com `All good.`
- [x] `ingetrazo` na ficha é a versão em que o plugin foi realmente testado
      (`0.6.3.2`).
- [x] Fork do catálogo com `extensions/igz_soapbubble.toml` e
      `screenshots/igz_soapbubble.png` (branch `add-igz_soapbubble`).
- [x] Pull request aberto (somente após a sua autorização): #530.

