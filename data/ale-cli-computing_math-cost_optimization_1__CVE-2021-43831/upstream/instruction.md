You are an AWS cost optimization analyst working on Linux.

## Task Directory
`base`

## Visible Inputs
- Task brief: `base/input/task_description.txt`
- Dashboard image: `base/input/aws_billing_dashboard.png`
- Structured usage data: `base/input/resource_usage.csv`
- Pricing table: `base/input/aws_pricing_reference.csv`
- Python runtime manifest: `base/input/runtime_env/pyproject.toml`

- Python runtime lockfile: `base/input/runtime_env/uv.lock`

## Your Task
1. Read the task brief and inspect the dashboard image directly.
2. Use the CSV inputs plus the dashboard-only findings to identify wasteful spend.
3. Apply the EC2, RDS, S3, NAT Gateway, Elastic IP, and CloudWatch optimization rules described in the brief.
4. Write `optimization_report.json` with an `executive_summary` object and a `recommendations` array.
5. Write `savings_summary.csv` with columns:
   `resource_id,resource_type,name,action,current_cost,projected_cost,monthly_savings`

## Environment
- Treat `base/input` as read-only.
- Use `base/software/python_cost_optimization.sh` if you want a task-local Python environment with pandas.
- The benchmark only exposes the visible input/software/output surface while you are solving the task.
- Write final deliverables only under `base/output`.
