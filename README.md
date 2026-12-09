# Sincronizador SEI · SUPRA

Aplicativo estático, processamento local no navegador, sem upload das planilhas. Use os campos das 1ª a 5ª CPPAD e DEFOF. Apenas uma fonte é necessária; inclua a DEFOF em cada lote quando disponível para assegurar sua precedência. Não há banco de dados nem histórico persistente de precedência entre sessões.

## Regras
- Busca primeiro SEI nas colunas A/H, fallback segundo, sem espaços. Reporta todas as linhas encontradas e protege duplicidades ambíguas.
- Comissão de origem deve coincidir com CPPAD do destino quando cadastrada; não substitui uma comissão preenchida. Na 2ª/3ª/4ª CPPAD, preenche dados faltantes com correspondência comprovada. Duplicidade só é desambiguada por comissão e data de instauração exatas e únicas. Avisos precisam ser conferidos.
- Existentes: fase, revisão e preenchimento seguro de H/I/K na 2ª/3ª/4ª CPPAD; preserva campos divergentes. Inclusões ao final. DEFOF vence fase não vazia de qualquer comissão no mesmo lote, nunca um lote anterior. Novo processo exclusivo DEFOF requer comissão identificada.
- 4ª CPPAD: somente XLSX abaixo do último separador vermelho vazio, confirmado pelo estilo real. Sem separador reconhecido, bloqueia a importação. `finalizado Comissão` não significa PAD finalizado: preserva a fase existente e aponta aviso; novos processos com essa fase ficam bloqueados. SEIs agregados continuam pendentes de revisão.
- Formatos por cabeçalho, não por posição. DEFOF real ainda precisa de homologação: cabeçalhos não reconhecidos ou ambíguos bloqueiam a análise. Não usar dados oficiais no repositório.
- Exporta nova cópia, verifica componentes XLSX e células não autorizadas. Datas gravadas no padrão dd/mm/aaaa; estilos antigos não são reformatados globalmente para preservar as demais abas.

## Publicação
Settings > Pages > GitHub Actions. Workflow executa testes sintéticos antes de publicar. Confira a abertura do arquivo final no Excel antes do uso institucional.

## Demonstração e histórico
Acesso de demonstração no cliente, sem autenticação real. A verificação é pública e contornável; não use senha institucional. Histórico local por navegador, compartilhado entre os três usuários de teste no mesmo perfil de navegador. Registra exportações validadas e linhas, fontes, comissões, status e colunas, sem guardar SEI ou conteúdo das planilhas. Não é auditoria confiável nem prova de substituição do arquivo original. DEFOF é lida por último e gravada por último quando presente; nenhuma fonte individual é obrigatória.

## Identificação de acesso
Cada entrada de demonstração gera UUID de sessão, data/hora e IP fictício reservado para documentação (192.0.2.42). Não consulta IP real nem envia dados a terceiros. Sessão local expira após oito horas; recarregar a aba não cria nova entrada. A saída encerra o worker e limpa os dados de importação da interface. O histórico local não constitui trilha de auditoria segura.

O relatório JSON inclui manifesto versionado: hash do destino, hashes das fontes por comissão, data e identificador determinístico do lote. O arquivo é baixado localmente; não é enviado a servidores pelo aplicativo. Linhas explicativas de sindicâncias não contam como processos independentes.

Repetir um lote no mesmo dia sem alterações reais retorna SEM ALTERAÇÃO. Novos registros bloqueados não reservam linhas. Comissões distintas não podem assumir o mesmo registro sem comissão. Relatórios JSON (valores canônicos) e CSV (visualização protegida contra fórmulas) são baixados localmente.

Fases fora do catálogo reconhecido são bloqueadas (não confundir proposta ou resultado com fase). O teste de navegador confere responsividade da prévia, manifesto JSON e download CSV.

Central de pendências: lista referências de grupos da 4ª CPPAD com correspondências na coluna A, sem mesclar ou criar sindicâncias automaticamente. Duplicidade ambígua permite escolha justificada somente entre linhas elegíveis da mesma comissão; o motor recalcula toda a prévia e preserva a prioridade DEFOF. O dashboard usa dados da planilha antes da importação e histórico local; não representa banco institucional nem produtividade individual. Decisões e referências ficam na sessão e relatório JSON, não no histórico persistente.

## Acervo e quinzenas (teste local)
IndexedDB mantém duas versões distintas por tipo (Bruta/Refinada) e lotes quinzenais em transação. Cada exportação XLSX validada registra a prévia, fontes e período de referência, e avança as versões da Bruta se o hash da origem coincide com a versão atual. A Refinada é carregada separadamente, sem inferir equivalências. Relatórios leem valores existentes, não recalculam fórmulas nem somam estoques mensais. Limpar quinzenas preserva versões; excluir acervo remove tudo. Dados ficam no perfil do navegador, não na nuvem; não usar em computadores compartilhados nem com dados oficiais sem autorização e autenticação real. Nenhum arquivo institucional no GitHub.

Auditoria de preenchimento (v14): identifica endereço Excel real, campo, referência e prioridade sugerida nas abas de cada versão. Distingue vazio, marcador, fórmula sem cache e erro Excel; zero não é vazio. Linhas com dados sem SEI reconhecido entram na auditoria, mas não no total de processos reconhecidos. Não classifica lacunas condicionais ou períodos não fechados como erros obrigatórios. Filtra por campo, tipo/data, prioridade e linha/SEI; CSV filtrado e JSON geral. Versões antigas podem ser reanalisadas sem rotacionar o arquivo.

V15: aba Pendências independente, filtros por planilha/versão/aba (incluindo todas as abas), colunas explícitas de linha, coluna e endereço Excel copiável. Campos do dashboard abrem diretamente as linhas correspondentes. Acervos antigos são reanalisados localmente sem rotacionar arquivos; reenvio de hash idêntico atualiza somente o relatório.

## Railway
Dockerfile gera o runtime Pyodide e os arquivos versionados antes de servir o site. O servidor expõe `/health`, sem upload nem banco remoto. O acervo IndexedDB permanece no navegador e não migra automaticamente de github.io para o domínio Railway. Baixe as versões e relatórios antes de trocar de endereço; use exclusivamente dados de teste enquanto a autenticação é demonstrativa.

## Railway v16 — acervo autenticado
O Railway usa uma API autenticada por cookie HttpOnly/Secure/SameSite, usuários com PBKDF2 e sessões de oito horas. SQLite no volume /data mantém arquivos, duas versões por tipo, lotes e registros de acesso. O servidor reexecuta o motor com as fontes antes de aceitar cada lote, verifica hash da versão atual e id do lote, e grava em transação. Reset restrito ao administrador. GitHub Pages permanece demonstração isolada (não recebe dados do Railway). Arquivos antigos do navegador precisam ser baixados e reenviados pelo operador autorizado. Não utilizar dados reais sem autorização institucional, avaliação LGPD e política de backup. Variáveis SEI_USERS_JSON (hashes/salt/role), SEI_ORIGIN e SEI_DATA_DIR; senha pode ser trocada pela interface.

Testes da API (`tests/test_server.py`): login, requisição de origem não autorizada, arquivos privados, permissões de operador, versionamento, conflito de hash, lote reexecutado e idempotente, limpeza sem apagar versões, registro de operações e logout. Senhas são alteráveis por formulário mascarado. Limite de 30 MB por arquivo e 90 MB por lote; volume inicial de 500 MB. O uso de dados reais exige autorização e política de retenção/backup.

Rotação de credenciais Railway: atualizar os hashes/salts em SEI_USERS_JSON e definir um novo identificador SEI_CREDENTIAL_ROTATION. Na inicialização a rotação é aplicada uma única vez, encerra sessões dos usuários configurados e preserva o acervo. Reinícios não redefinem senhas alteradas posteriormente pelos usuários.

### v17 · Interface mais leve
Navegação compacta, superfícies sem contornos redundantes, uploads em uma linha por fonte, tabelas com linhas alternadas, tipografia mais leve, regras do lote em detalhes expansíveis, textos reduzidos e manutenção do acervo separada. Nenhuma alteração de regras de sincronização, esquema de dados, credenciais ou arquivos.

### v18 — controle e integridade
Comparação somente leitura, bloqueio de perda de dados na substituição da Bruta, consulta paginada de processos, trilha por célula para novas operações, indicadores da Bruta salva e prévia CSV da Refinada por comissão atual. Recuperação administrativa com justificativa e proteção contra alterações posteriores. Backups SQLite diários locais (até três, condicionados ao espaço), com exportação exclusiva de administrador; não são backups externos. Nenhuma integração automática com OneDrive sem credenciais e autorização institucional. As datas de prescrição não são recalculadas e os resultados da prévia não substituem indicadores homologados.

### v19 — organização visual
Navegação lateral em telas grandes e horizontal no celular. Bruta atual separada da prévia do lote, indicadores por comissão e fase, ficha do processo em campos e histórico em colunas antes/depois. Relatórios e manutenção recolhíveis. Nenhuma alteração no motor, banco, autenticação ou OneDrive.
