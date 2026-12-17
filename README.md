# ShopEasy: sample shop for AWS Project 1

You do not need a real business to do Project 1. This folder **is** your shop.
It is a small website where people see products, place an order, and the order is saved in a database.
Your job in Project 1 is not to build a shop. Your job is to run this shop on AWS
so that it **never goes down**. That is what cloud engineers do.

## What is inside

| File | What it is |
| --- | --- |
| `app.py` | The shop website (Python, Flask). About 200 lines. You do not need to change it. |
| `requirements.txt` | The Python packages the shop needs. |
| `user-data.sh` | A script you paste into the EC2 launch template. Every new server runs it once to install and start the shop. |

## What the shop shows

- **Home page:** 6 products with prices and "Buy now" buttons.
- **Order page:** a form (name, phone, city, quantity). The order is saved in the database.
- **/orders page:** the last 20 orders, and **which server saved each one**.
- **Top right corner, on every page:** "Served by i-0abc... in ap-south-1a". Refresh the page a few times
  and you will see it change between servers and zones. That is your load balancer working. Screenshot this
  for your README and LinkedIn post.
- **/health:** the health-check address for the load balancer. It says "ok" only when the database answers.

## Step 0: try it on your laptop (optional, 10 minutes)

```
python -m pip install --user flask
python app.py
```

Open http://localhost:8080 in your browser. On your laptop it uses a small test database file,
not PostgreSQL. That is fine for a first look.

## Step 1: put it on your GitHub

1. Create a new public repo on GitHub called `shopeasy`.
2. Click **Add file > Upload files > choose your files**, select all 4 files, and commit.

## Step 2: how each part connects to the project stages

| Project stage (from the PDF) | What you do with this code |
| --- | --- |
| Stage 1, Network | Nothing yet. Build the VPC first. |
| Stage 2, Database | Create RDS PostgreSQL. Set **Initial database name** to `shopeasy`. Choose **Manage master credentials in AWS Secrets Manager**. Note the endpoint and the secret name. |
| Stage 3, Servers | Open `user-data.sh`, fill in the 4 lines at the top (your GitHub link, DB endpoint, secret name). Paste it into the launch template's User data box. |
| Stage 4, Edge | Upload 6 product photos to S3 in a folder called `images`, named `kurta.jpg`, `jacket.jpg`, `shoes.jpg`, `saree.jpg`, `wallet.jpg`, `sherwani.jpg`. Put the CloudFront address in `IMAGE_BASE_URL`. Until then, the shop shows coloured boxes instead of photos. |
| Stage 5, Operate | Use `/health` as the alarm signal. Do the failure test (below). |

## Settings the servers need

- **Launch template:** Amazon Linux 2023 image.
- **Target group:** port **8080**, health check path **/health**.
- **App security group:** allow port 8080 **only from the load balancer's security group**.
- **Database security group:** allow port 5432 **only from the app security group**.
- **IAM role for the servers** (instance profile) with:
  - `AmazonSSMManagedInstanceCore` (so you can log in with Session Manager, no SSH)
  - permission `secretsmanager:GetSecretValue` on your database secret only
- **Private subnets need the NAT gateway**, because each new server downloads code from GitHub and
  packages from the internet when it starts.

## The failure test (the best screenshot in your project)

1. Open the shop. Note which server answered.
2. In the EC2 console, **terminate** that server.
3. Keep refreshing the shop. It keeps working, because the other server answers.
4. Within a few minutes, Auto Scaling starts a new server by itself. Check the target group: it becomes healthy.
5. Place an order. Open `/orders`. All old orders are still there, because they live in RDS, not on the servers.

Write in your README: "Terminated one server; the site stayed up and Auto Scaling replaced it."
That one line answers the most common interview question about this project.

## If something does not work

| You see | Most likely reason |
| --- | --- |
| Targets "unhealthy" in the target group | App security group does not allow 8080 from the ALB, or the database is unreachable (check `/health` reason). |
| 502 Bad Gateway from the load balancer | The app is not running on the server. Log in with Session Manager and run `sudo journalctl -u shopeasy -n 50` and `sudo cat /var/log/cloud-init-output.log`. |
| "database unreachable" on `/health` | Database security group does not allow 5432 from the app security group, or wrong DB endpoint in user data. |
| User data stopped at the `aws secretsmanager` line | The server's IAM role is missing permission to read the secret. |
| User data stopped at `git clone` or `pip install` | No internet from the private subnet: check the NAT gateway and the private route table. |

## Keep in mind

- This is a learning app: there is no real payment and no login. That is fine. The project is about
  the AWS architecture, and you say so in your README.
- Never put the database password in GitHub. The script reads it from Secrets Manager.
- Destroy the NAT gateway, load balancer and RDS when you finish a session. They bill every hour.
