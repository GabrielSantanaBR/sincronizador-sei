# Integração proposta — sincronizador e sistema interno

Etapa de homologação, não conexão ativa ao banco ou OneDrive.

- Lote: hashes SHA-256 das fontes e versão de destino, origem, prévia, decisões e avisos. Prioridade DEFOF somente dentro do lote.
- Distinguir identidade principal, referência e relacionado. Múltiplas sindicâncias e vínculos ambíguos exigem revisão; nunca mesclar automaticamente.
- Adaptador privado: autenticar perfil, conferir versão do processo, usar RPC transacional específica para atualizar existentes. A importação do sistema interno preserva existentes; não reutilizar cegamente a RPC de cadastro histórico.
- OneDrive: identidade delegada, destino escolhido, inicialmente teste; baixar versão atual, gerar cópia validada, gravar condicionalmente por ETag e verificar conteúdo. Sem concorrência segura, não gravar automaticamente.
- Duas gravações independentes com reconciliação e recuperação; não são uma transação única.
- Aprovação do operador por célula/processo e auditoria centralizada antes/depois no ambiente privado.
- Não publicar dados reais, tokens, IDs de arquivos institucionais ou exportações no repositório público. Login atual é demonstrativo.

Antes de produção: homologar formatos das cinco CPPAD e DEFOF, fases, sindicâncias, concorrência e Excel Online. Definir autorização institucional, registro oficial e retenção. Nenhuma migração ou carga real executada.

O relatório local agora inclui `manifest` com `schema_version`, `rule_version`, `target_sha256`, `source_sha256`, `review_date` e `batch_id` determinístico. `items` é a prévia, não uma autorização de escrita. Um serviço futuro deve verificar todos os dados de novo, derivar a identidade do operador da sessão e rejeitar versão divergente. A data brasileira formatada para apresentação não substitui `review_date` ISO do manifesto.
