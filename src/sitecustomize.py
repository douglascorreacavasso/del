# -*- coding: utf-8 -*-
"""
sitecustomize.py
=================
Arquivo executado automaticamente pelo Python ao iniciar (se estiver no PATH).
Troca o engine padrão de pd.read_excel() para 'calamine' (Rust, ~50x mais rápido).

Gerado por: acelerar_leitura_excel.py
Data: 2026-05-04 01:54:30

Para desativar: deletar este arquivo.
"""
try:
    import pandas as _pd
    import python_calamine  # noqa: F401  (precisa estar instalado)

    # Salvar referência da função original
    _pd._read_excel_orig = _pd.read_excel

    def _read_excel_calamine(*args, **kwargs):
        """Versão acelerada: usa calamine por padrão se engine não foi especificado."""
        if 'engine' not in kwargs:
            kwargs['engine'] = 'calamine'
        try:
            return _pd._read_excel_orig(*args, **kwargs)
        except Exception:
            # Fallback pro openpyxl se calamine falhar
            kwargs.pop('engine', None)
            return _pd._read_excel_orig(*args, **kwargs)

    _pd.read_excel = _read_excel_calamine

except ImportError:
    pass  # pandas/calamine não disponível — segue normal
