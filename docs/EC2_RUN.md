# Running the pipeline on AWS EC2 (extra credit)

These steps run the containerized pipeline on a small Amazon Linux 2023 EC2
instance. Capture the evidence listed at the end, then **terminate the
instance** so it stops costing money.

## 1. Launch the instance (AWS Console)

1. EC2 > **Launch instance**.
2. Name: `airports-etl-demo`.
3. AMI: **Amazon Linux 2023** (64-bit x86).
4. Instance type: **t3.micro** or **t2.micro** (free-tier eligible).
5. Key pair: create or choose one (for example `airports-etl-key`) and download the `.pem` file.
6. Network: allow **SSH (22) from My IP** only. No other inbound ports are needed.
7. Storage: the default 8 GiB gp3 is enough.
8. Launch, then copy the **Instance ID** (`i-...`) and **Public IPv4 address**.

> Screenshot 1: the instance list showing the Instance ID, type and "Running" state.

## 2. Connect

```bash
chmod 400 airports-etl-key.pem
ssh -i airports-etl-key.pem ec2-user@<PUBLIC_IP>
```

(Or use **EC2 Instance Connect** from the console.)

## 3. Install Docker and Git

```bash
sudo dnf update -y
sudo dnf install -y docker git
sudo systemctl enable --now docker
sudo usermod -aG docker ec2-user
newgrp docker                 # or log out and back in
docker --version
```

## 4. Clone and build

```bash
git clone https://github.com/xsj9tt/ds22_ourairports.git
cd ds22_ourairports
docker build -t airports-etl .
```

## 5. Run the tests and the pipeline

```bash
docker run --rm airports-etl python -m pytest -v
mkdir -p output
docker run --rm -v "$(pwd)/data:/app/data" -v "$(pwd)/output:/app/output" airports-etl
```

> Screenshot 2: the pytest output (9 passed) and the pipeline's printed metrics.

Optional, on the full live data:

```bash
curl -fsSLo data/airports.csv https://davidmegginson.github.io/ourairports-data/airports.csv
curl -fsSLo data/countries.csv https://davidmegginson.github.io/ourairports-data/countries.csv
docker run --rm -v "$(pwd)/data:/app/data" -v "$(pwd)/output:/app/output" airports-etl \
  python -m etl.pipeline --airports data/airports.csv --countries data/countries.csv \
  --out output/airports_by_country_full.csv
```

Alternatively, skip the build and pull the published image (after the GHCR
package is public):

```bash
docker run --rm -v "$(pwd)/output:/app/output" ghcr.io/xsj9tt/ds22_ourairports:v1.0.0
```

## 6. Show the saved output

```bash
ls -l output/
head output/airports_by_country.csv
# Print the instance ID (Amazon Linux 2023 uses IMDSv2, which needs a token)
TOKEN=$(curl -s -X PUT http://169.254.169.254/latest/api/token -H "X-aws-ec2-metadata-token-ttl-seconds: 60")
curl -s -H "X-aws-ec2-metadata-token: $TOKEN" http://169.254.169.254/latest/meta-data/instance-id; echo
```

> Screenshot 3: `ls -l output/` and `head` of the CSV, with the instance ID
> printed in the same terminal so it is clearly from EC2.

## 7. Terminate the instance

Console: select the instance, **Instance state > Terminate instance**. Or with the CLI:

```bash
aws ec2 terminate-instances --instance-ids <INSTANCE_ID>
```

> Screenshot 4: the instance in the "Terminated" (or "Shutting-down") state.

## Evidence checklist

- [ ] Instance ID, type and Running state (console screenshot)
- [ ] `docker build` finishing successfully
- [ ] `docker run ... pytest -v` showing 9 passed
- [ ] `docker run ...` pipeline metrics output
- [ ] `ls -l output/` and `head output/airports_by_country.csv`
- [ ] Instance terminated
