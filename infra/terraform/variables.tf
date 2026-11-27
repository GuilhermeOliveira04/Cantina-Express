variable "aws_region" {
  description = "Região AWS. No Learner Lab permanece us-east-1."
  type        = string
  default     = "us-east-1"
}

variable "project_name" {
  description = "Prefixo dos recursos."
  type        = string
  default     = "cantina-express"
}

variable "db_username" {
  description = "Usuário master do RDS PostgreSQL."
  type        = string
  default     = "postgres"
}

variable "db_password" {
  description = "Senha master do RDS. Informe em terraform.tfvars, nunca no código."
  type        = string
  sensitive   = true
}

variable "ssh_public_key_path" {
  description = "Caminho da chave pública SSH registrada na EC2."
  type        = string
  default     = "~/.ssh/cantina-key.pub"
}
