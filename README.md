# Sincronizador SEI · SUPRA

Aplicativo estático, processamento local no navegador, sem upload das planilhas. Use os campos das 1ª a 5ª CPPAD e DEFOF. Apenas uma fonte é necessária; inclua a DEFOF em cada lote quando disponível para assegurar sua precedência. Não há banco de dados nem histórico persistente de precedência entre sessões.

## Regras
- Busca primeiro SEI nas colunas A/H, fallback segundo, sem espaços. Reporta todas as linhas encontradas e protege duplicidades ambíguas.
- Comissão de origem deve coincidir com CPPAD do destino, salvo DEFOF, que é a fonte superior de fase. Não muda a comissão existente. Avisos precisam ser conferidos.
- Existentes: somente fase (se diferente) e data de revisão. Inclusões: campos correspondentes, comissão, data, ao final. DEFOF vence fase não vazia de qualquer comissão no mesmo lote. Novo processo exclusivo DEFOF requer comissão identificada.
- Formatos por cabeçalho, não por posição. DEFOF real ainda precisa de homologação: cabeçalhos não reconhecidos ou ambíguos bloqueiam a análise. Não usar dados oficiais no repositório.
- Exporta nova cópia, verifica componentes XLSX e células não autorizadas. Datas gravadas no padrão dd/mm/aaaa; estilos antigos não são reformatados globalmente para preservar as demais abas.

## Publicação
Settings > Pages > GitHub Actions. Workflow executa testes sintéticos antes de publicar. Confira a abertura do arquivo final no Excel antes do uso institucional.
