# LEIAME — Instalar o botão e as macros

O Python **não consegue** criar um `.xlsm` com macro do zero (o VBA é um binário proprietário
do Excel). Então funciona assim: **você monta o modelo UMA VEZ**, e daí em diante **todo painel
gerado já sai com a macro e o botão dentro**.

---

## Passo 1 — Rode o `.bat` normalmente

Gera o `PAINEL_2956.xlsx`.

## Passo 2 — Abra o `PAINEL_2956.xlsx` e importe as macros

1. `Alt + F11` (abre o editor VBA)
2. Menu **Arquivo → Importar Arquivo…**
3. Escolha o **`PainelMega.bas`**

## Passo 3 — Cole isto no `EstaPasta_de_trabalho` (ThisWorkbook)

Ainda no editor VBA, no painel da esquerda, dê **duplo clique em `EstaPasta_de_trabalho`**
e cole:

```vb
Private Sub Workbook_Open()
    On Error Resume Next
    CriarBotoes
End Sub
```

> Isto faz os botões **se recriarem sozinhos** toda vez que o arquivo abrir.
> É o que garante que os painéis futuros também venham com botão.

## Passo 4 — Instale os botões

`Alt + F8` → escolha **`InstalarBotoes`** → **Executar**

Vão aparecer dois botões no topo de cada aba:

- **`>> PINTAR ACERTOS`**
- **`Limpar`**

## Passo 5 — Salve como MODELO

**Arquivo → Salvar como** → tipo **“Pasta de Trabalho Habilitada para Macro (\*.xlsm)”**

Nome do arquivo: **`MODELO_MACROS.xlsm`**
Local: **a mesma pasta do `CONSOLIDAR.bat`**

---

## Pronto. Daqui pra frente:

Toda vez que você rodar o `.bat`, o Python **acha o `MODELO_MACROS.xlsm`** e gera
**`PAINEL_2957.xlsm`** — já com macro, já com botão, já funcionando.

O console vai confirmar:

```
(MODELO_MACROS.xlsm achado -> gerando .xlsm COM MACRO)
>>> PAINEL : ...\PAINEL_2957.xlsm   [COM MACRO]
```

---

## Como usar no dia a dia

1. Saiu o sorteio → abre o `PAINEL_xxxx.xlsm`
2. Clica em **`>> PINTAR ACERTOS`**
3. Digita `19,28,36,37,48,52` (ou já deixa colado em `PAINEL!C4`)
4. Ele pinta **COMPARATIVO**, **RANKING** e **COBERTURA** de uma vez, preenche o
   `CONFERE`, calcula média, z-score e veredito, e mostra tudo num aviso.

> Se o Excel avisar “Macros desabilitadas”, clique em **Habilitar Conteúdo** na
> barra amarela.
