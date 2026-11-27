output "alb_dns_name" {
  description = "DNS público do Application Load Balancer."
  value       = aws_lb.app.dns_name
}

output "ec2_public_ip" {
  description = "IP público da instância da aplicação."
  value       = aws_instance.app.public_ip
}

output "rds_endpoint" {
  description = "Endpoint do RDS PostgreSQL."
  value       = aws_db_instance.postgres.endpoint
}

output "s3_bucket_name" {
  description = "Nome do bucket S3 privado de imagens."
  value       = aws_s3_bucket.images.bucket
}
