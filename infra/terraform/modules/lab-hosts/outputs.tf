output "hosts" {
  description = "Private endpoints, dedicated disk IDs and instance IDs for future runtime placement."
  value       = {
    for name, instance in aws_instance.node : name => {
      instance_id    = instance.id
      private_ip     = instance.private_ip
      data_volume_id = try(aws_ebs_volume.data[name].id, null)
    }
  }
}
