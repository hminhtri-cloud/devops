# Intentionally insecure regression fixture, OUTSIDE the scanned/deployed tree.
resource "aws_security_group" "insecure" {
  name        = "negative-test-only"
  description = "Checkov MUST reject this public SSH rule"
  vpc_id      = "vpc-00000000000000000"
  ingress {
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
