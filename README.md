# projeto3

## Recuperação de senha

O fluxo de recuperação usa o token nativo do Django (`PasswordResetTokenGenerator`),
com validade de uma hora por padrão (`PASSWORD_RESET_TIMEOUT`). Os tokens deixam
de ser válidos depois que a senha é alterada. O usuário solicita um link em
`/recovery`; o sistema responde com a mesma mensagem para endereços cadastrados
ou não, evitando revelar quais contas existem.
São permitidas cinco solicitações por endereço IP em cada janela de 15 minutos;
em produção com múltiplos processos/servidores, configure um cache compartilhado
do Django para que o limite seja comum a todas as instâncias.

Em desenvolvimento, se SMTP não estiver configurado, o Django imprime a mensagem
no terminal do servidor (backend de console); ela **não é entregue** ao e-mail.
Para Gmail, habilite a verificação em duas etapas na conta e gere uma senha de
app (não use a senha normal da conta). Copie `projeto3-main/.env.example` para
`projeto3-main/.env` e preencha `EMAIL_HOST_USER` e `EMAIL_HOST_PASSWORD` com o
endereço Gmail e a senha de app de 16 caracteres (sem espaços). O `.env` local é
ignorado pelo Git. Reinicie o servidor depois de alterar esse arquivo.

```text
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_HOST_USER=seu-endereco@gmail.com
EMAIL_HOST_PASSWORD=sua-senha-de-app
EMAIL_USE_TLS=true
EMAIL_USE_SSL=false
DEFAULT_FROM_EMAIL=seu-endereco@gmail.com
```

O link gerado usa o host da solicitação. Se o site estiver publicado ou acessível
por um endereço encaminhado do VS Code, defina `PASSWORD_RESET_BASE_URL` no `.env`
para a URL pública (por exemplo, `https://seu-dominio.example`); não use
`localhost` para destinatários em outros dispositivos. Também é possível definir
`EMAIL_BACKEND` e `EMAIL_TIMEOUT`. Nunca salve credenciais reais no repositório.
Para testar o fluxo sem SMTP, os testes usam o backend de e-mail em memória do
Django.

Para executar por um endereço encaminhado (por exemplo, GitHub Codespaces),
configure no `.env` o hostname exato em `ALLOWED_HOSTS` e sua origem HTTPS em
`CSRF_TRUSTED_ORIGINS`, sem caminho nem barra final. Exemplo:

```text
ALLOWED_HOSTS=localhost,127.0.0.1,seu-app-8000.app.github.dev
CSRF_TRUSTED_ORIGINS=https://seu-app-8000.app.github.dev
```

Separe múltiplos hosts/origens por vírgula e reinicie o servidor depois de
alterar o `.env`. Abra e envie cada formulário usando o mesmo endereço e
protocolo; não alterne entre `localhost`, `127.0.0.1` e o endereço encaminhado.

Execute os testes a partir do diretório `projeto3-main`:

```sh
python manage.py test
```
