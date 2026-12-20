Attribute VB_Name = "PainelMega"
'==================================================================
'  PAINEL MEGA  -  MACROS
'  Pinta as dezenas certas DIRETO na celula (Interior.Color).
'  Nao usa formatacao condicional, nao usa formula entre abas.
'
'  INSTALAR (uma vez so):
'    1. Abra o PAINEL_xxxx.xlsx
'    2. Alt + F11
'    3. Menu Arquivo > Importar Arquivo > escolha PainelMega.bas
'    4. Alt + F8  >  rode  InstalarBotoes
'    5. Salve como  MODELO_MACROS.xlsm  na MESMA pasta do .bat
'
'  A partir dai o consolidar_chutes.py gera direto em .xlsm,
'  ja com as macros e os botoes dentro.
'==================================================================
Option Explicit

Public Const AMARELO As Long = 5296895     ' amarelo forte
Public Const CINZA   As Long = 15921906    ' fundo neutro
Private Const SD1 As Double = 0.7027       ' desvio-padrao de 1 chute (6 de 60)
Private Const ACASO As Double = 0.6


'==================================================================
'  BOTAO PRINCIPAL  ->  PINTA TUDO, EM TODAS AS ABAS
'==================================================================
Public Sub PintarTudo()
    Dim dz(1 To 6) As Long
    Dim s As String

    s = Sheets("PAINEL").Range("C4").Value
    If Trim(s) = "" Then
        s = InputBox("Cole as 6 dezenas do sorteio novo:" & vbCrLf & _
                     "(ex.: 19,28,36,37,48,52)", "Painel Mega")
        If Trim(s) = "" Then Exit Sub
    End If

    If Not LerDezenas(s, dz) Then Exit Sub
    Sheets("PAINEL").Range("C4").Value = FormatarLista(dz)

    Application.ScreenUpdating = False
    LimparPintura

    Dim acertos() As Long
    acertos = PintarComparativo(dz)      ' devolve os CONFERE de cada linha
    PintarRanking dz
    PreencherCobertura
    AtualizarPainel acertos

    Application.ScreenUpdating = True

    Dim n As Long, soma As Double, i As Long
    For i = LBound(acertos) To UBound(acertos)
        n = n + 1
        soma = soma + acertos(i)
    Next i

    Dim media As Double, z As Double, vered As String
    If n > 0 Then
        media = soma / n
        z = (media - ACASO) / (SD1 / Sqr(n))
        If Abs(z) < 2 Then
            vered = "DENTRO DO ACASO"
        ElseIf z > 0 Then
            vered = "ACIMA DO ACASO  (so vira evidencia se repetir)"
        Else
            vered = "ABAIXO DO ACASO"
        End If
    End If

    Sheets("PAINEL").Activate
    MsgBox "Pintura concluida em todas as abas." & vbCrLf & String(38, "-") & vbCrLf & _
           "dezenas         : " & FormatarLista(dz) & vbCrLf & _
           "tecnicas        : " & n & vbCrLf & _
           "media de acertos: " & Format(media, "0.000") & " / 6" & vbCrLf & _
           "acaso puro      : " & ACASO & " / 6" & vbCrLf & _
           "z-score         : " & Format(z, "+0.00;-0.00") & vbCrLf & _
           String(38, "-") & vbCrLf & vered, vbInformation, "Painel Mega"
End Sub


'==================================================================
'  COMPARATIVO  ->  pinta p1..p6 (col M:R) e preenche CONFERE (col S)
'==================================================================
Private Function PintarComparativo(dz() As Long) As Long()
    Dim ws As Worksheet, ult As Long, r As Long, c As Long
    Dim cnt As Long, res() As Long, i As Long

    Set ws = Sheets("COMPARATIVO")
    ult = ws.Cells(ws.Rows.Count, "C").End(xlUp).Row
    If ult < 3 Then
        ReDim res(0 To 0)
        PintarComparativo = res
        Exit Function
    End If

    ReDim res(1 To ult - 2)

    For r = 3 To ult
        cnt = 0
        For c = 13 To 18                       ' M..R  =  p1..p6
            If EstaNaLista(ws.Cells(r, c).Value, dz) Then
                ws.Cells(r, c).Interior.Color = AMARELO
                ws.Cells(r, c).Font.Bold = True
                cnt = cnt + 1
            End If
        Next c

        If ws.Cells(r, 13).Value = "" Then
            ws.Cells(r, 19).Value = ""         ' tecnica sem chute p/ o proximo
            res(r - 2) = 0
        Else
            ws.Cells(r, 19).Value = cnt
            res(r - 2) = cnt
            If cnt >= 3 Then
                ws.Cells(r, 19).Interior.Color = AMARELO
                ws.Cells(r, 19).Font.Bold = True
            End If
        End If
    Next r

    PintarComparativo = res
End Function


'==================================================================
'  RANKING  ->  pinta a linha inteira da dezena que saiu
'==================================================================
Private Sub PintarRanking(dz() As Long)
    Dim ws As Worksheet, ult As Long, r As Long, acum As Long
    Set ws = Sheets("RANKING")
    ult = ws.Cells(ws.Rows.Count, "B").End(xlUp).Row
    acum = 0

    For r = 2 To ult
        If EstaNaLista(ws.Cells(r, 2).Value, dz) Then
            ws.Range(ws.Cells(r, 1), ws.Cells(r, 8)).Interior.Color = AMARELO
            ws.Cells(r, 5).Value = 1
            acum = acum + 1
        Else
            ws.Cells(r, 5).Value = 0
        End If
        ws.Cells(r, 6).Value = acum                          ' acumulado observado
        ws.Cells(r, 7).Value = Round(6 * (r - 1) / 60, 2)    ' acumulado do acaso
    Next r
End Sub


'==================================================================
'  COBERTURA  ->  curva observado x acaso (top-K)
'==================================================================
Private Sub PreencherCobertura()
    Dim cb As Worksheet, rk As Worksheet, r As Long, k As Long
    Set cb = Sheets("COBERTURA")
    Set rk = Sheets("RANKING")

    r = 3
    Do While cb.Cells(r, 1).Value <> "" And IsNumeric(cb.Cells(r, 1).Value)
        k = cb.Cells(r, 1).Value
        If k + 1 <= rk.Cells(rk.Rows.Count, "B").End(xlUp).Row Then
            cb.Cells(r, 2).Value = Application.Sum(rk.Range(rk.Cells(2, 5), rk.Cells(k + 1, 5)))
        Else
            cb.Cells(r, 2).Value = ""
        End If
        If cb.Cells(r, 2).Value <> "" Then
            cb.Cells(r, 4).Value = cb.Cells(r, 2).Value - cb.Cells(r, 3).Value
            If cb.Cells(r, 4).Value > 1.5 Then
                cb.Cells(r, 4).Interior.Color = AMARELO
                cb.Cells(r, 4).Font.Bold = True
            End If
        End If
        r = r + 1
    Loop
End Sub


'==================================================================
'  PAINEL  ->  KPIs e distribuicao (valores, nao formulas)
'==================================================================
Private Sub AtualizarPainel(acertos() As Long)
    Dim P As Worksheet, C As Worksheet
    Dim n As Long, soma As Double, i As Long, k As Long
    Dim media As Double, z As Double
    Dim melhor As Long, iMelhor As Long
    Dim dist(0 To 6) As Long

    Set P = Sheets("PAINEL")
    Set C = Sheets("COMPARATIVO")

    melhor = -1
    For i = LBound(acertos) To UBound(acertos)
        If C.Cells(i + 2, 13).Value <> "" Then
            n = n + 1
            soma = soma + acertos(i)
            dist(acertos(i)) = dist(acertos(i)) + 1
            If acertos(i) > melhor Then
                melhor = acertos(i)
                iMelhor = i + 2
            End If
        End If
    Next i

    If n = 0 Then Exit Sub
    media = soma / n
    z = (media - ACASO) / (SD1 / Sqr(n))

    P.Range("F9").Value = n
    P.Range("F10").Value = Round(media, 3)
    P.Range("F11").Value = ACASO
    P.Range("F12").Value = Round(z, 2)
    If Abs(z) < 2 Then
        P.Range("F13").Value = "DENTRO DO ACASO"
    ElseIf z > 0 Then
        P.Range("F13").Value = "ACIMA DO ACASO"
    Else
        P.Range("F13").Value = "ABAIXO DO ACASO"
    End If
    P.Range("F13").Font.Bold = True
    P.Range("F14").Value = C.Cells(iMelhor, 3).Value
    P.Range("F15").Value = melhor

    ' distribuicao observada do concurso novo (coluna D do quadro)
    For k = 0 To 6
        P.Cells(19 + k, 4).Value = dist(k)
    Next k
End Sub


'==================================================================
'  LIMPAR toda a pintura
'==================================================================
Public Sub LimparPintura()
    Dim ws As Worksheet, ult As Long, r As Long

    Set ws = Sheets("COMPARATIVO")
    ult = ws.Cells(ws.Rows.Count, "C").End(xlUp).Row
    If ult >= 3 Then
        With ws.Range(ws.Cells(3, 13), ws.Cells(ult, 19))
            .Interior.Pattern = xlNone
            .Font.Bold = False
        End With
        For r = 3 To ult
            If ws.Cells(r, 13).Value <> "" Then
                ws.Range(ws.Cells(r, 13), ws.Cells(r, 18)).Interior.Color = 16247773
            End If
        Next r
    End If

    Set ws = Sheets("RANKING")
    ult = ws.Cells(ws.Rows.Count, "B").End(xlUp).Row
    If ult >= 2 Then
        With ws.Range(ws.Cells(2, 1), ws.Cells(ult, 8))
            .Interior.Pattern = xlNone
        End With
    End If

    Set ws = Sheets("COBERTURA")
    ws.Range("D3:D70").Interior.Pattern = xlNone
    ws.Range("D3:D70").Font.Bold = False
End Sub


'==================================================================
'  INSTALAR BOTOES  ->  cria o botao em todas as abas (rode 1x)
'==================================================================
Public Sub InstalarBotoes()
    CriarBotoes
    MsgBox "Botoes instalados." & vbCrLf & vbCrLf & _
           "AGORA SALVE COMO:  MODELO_MACROS.xlsm" & vbCrLf & _
           "na mesma pasta do CONSOLIDAR.bat." & vbCrLf & vbCrLf & _
           "A partir dai, todo PAINEL gerado ja sai com macro e botao.", _
           vbInformation
End Sub

' chamada pelo Workbook_Open -> recria os botoes toda vez que o arquivo abre
Public Sub CriarBotoes()
    Dim ws As Worksheet, b As Button, i As Long

    For Each ws In ThisWorkbook.Worksheets
        For i = ws.Shapes.Count To 1 Step -1
            If Left(ws.Shapes(i).Name, 3) = "btn" Then ws.Shapes(i).Delete
        Next i
    Next ws

    For Each ws In ThisWorkbook.Worksheets
        If ws.Name <> "APRENDIZADO" And ws.Name <> "EVOLUCAO" Then
            Set b = ws.Buttons.Add(ws.Range("A1").Left + 4, _
                                   ws.Range("A1").Top + 2, 170, 26)
            b.Name = "btnPintar"
            b.Caption = ">> PINTAR ACERTOS"
            b.OnAction = "PintarTudo"
            b.Font.Bold = True

            Set b = ws.Buttons.Add(ws.Range("A1").Left + 180, _
                                   ws.Range("A1").Top + 2, 90, 26)
            b.Name = "btnLimpar"
            b.Caption = "Limpar"
            b.OnAction = "LimparPintura"
        End If
    Next ws

End Sub


'==================================================================
'  APOIO
'==================================================================
Private Function LerDezenas(s As String, dz() As Long) As Boolean
    Dim p() As String, i As Long, n As Long
    s = Replace(Replace(Replace(Replace(s, " ", ""), ";", ","), "-", ","), vbTab, "")
    p = Split(s, ",")
    If UBound(p) <> 5 Then
        MsgBox "Preciso de exatamente 6 dezenas. Voce mandou " & (UBound(p) + 1) & ".", _
               vbExclamation
        LerDezenas = False
        Exit Function
    End If
    For i = 0 To 5
        If Not IsNumeric(p(i)) Then
            MsgBox "'" & p(i) & "' nao e numero.", vbExclamation
            LerDezenas = False
            Exit Function
        End If
        n = CLng(p(i))
        If n < 1 Or n > 60 Then
            MsgBox "Dezena fora de 1..60: " & n, vbExclamation
            LerDezenas = False
            Exit Function
        End If
        dz(i + 1) = n
    Next i
    LerDezenas = True
End Function

Private Function EstaNaLista(v As Variant, dz() As Long) As Boolean
    Dim i As Long
    If Not IsNumeric(v) Then Exit Function
    If Trim(CStr(v)) = "" Then Exit Function
    For i = 1 To 6
        If CLng(v) = dz(i) Then
            EstaNaLista = True
            Exit Function
        End If
    Next i
End Function

Private Function FormatarLista(dz() As Long) As String
    Dim i As Long, s As String
    For i = 1 To 6
        s = s & IIf(i > 1, ",", "") & Format(dz(i), "00")
    Next i
    FormatarLista = s
End Function
