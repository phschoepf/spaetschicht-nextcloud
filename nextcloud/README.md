# Spätschicht Nextcloud Setup on Hetzner

*Forked from https://github.com/phschoepf/pembau-nextcloud on 2026-01-28*

## Infrastructure
* CX22 instance (2 vCPU, 4GB RAM) in Falkenstein locoation
* Debian 12
* Add public IPv4 address
* Add SSH key
* Firewall: allow `tcp:22,80,443`, `icmp`

## Setup
### DNS
In order for the Let's Encrypt auto-setup to work, you need to have a public domain, not only an IP. Set up *two* DNS A records at your DNS provider pointing to your server's public IP. One will point to the Nextcloud instance, the other to the Euro-Office server for Nextcloud Office.
- `nextcloud.spaetschicht.art` for Nextcloud
- `office.nextcloud.spaetschicht.art` for Euro-Office

### Set up Docker prerequisites
1. SSH into the instance using the SSH identity whose public key we registered at VM creation: `ssh root@<external_ip> -i ~/.ssh/<private_key>`
2. Update the installed packages: `apt update && apt upgrade -y`
3. Install docker using the official docs: https://docs.docker.com/engine/install/debian/#install-using-the-repository
4. Configure Docker logging: create a file `/etc/docker/daemon.json` with the following content:

```json
{
  "log-driver": "local"
}
```

5. Restart the Docker service: `systemctl restart docker`

### Drop root privileges
1. Set a strong root password: `sudo passwd`
2. Create a new user: `adduser dockeruser --disabled-password --gecos ""`
3. Add the user to the `docker` group: `usermod -aG docker dockeruser`
4. Copy root's SSH public key to the new user: `mkdir /home/dockeruser/.ssh && cp ~/.ssh/authorized_keys /home/dockeruser/.ssh/ && chown -R dockeruser:dockeruser /home/dockeruser/.ssh`
5. Exit the root session and reconnect as the new user: `ssh dockeruser@<external_ip> -i ~/.ssh/<private_key>`
6. Get root privileges with `su` and the root password
7. As the root user, disable root SSH login: `nano /etc/ssh/sshd_config` and set `PermitRootLogin no`, `PasswordAuthentication no`, and comment out `Subsystem sftp /usr/lib/openssh/sftp-server`
8. Restart SSH service: `systemctl restart sshd`

Trying to log in with `ssh root@<external_ip> -i ~/.ssh/<private_key>` should now fail.

### Install Nextcloud
1. Create a directory for the Nextcloud setup: `mkdir nextcloud && cd nextcloud`
2. From the local machine, copy all files from this repo into the directory using `scp -r <path_to_repo>/* dockeruser@<external_ip>:~/nextcloud/`
3. Create files `creds/db_root`, `creds/db_user`, `creds/nc_admin` with credentials for the MySQL root user, the Nextcloud MySQL user, and the Nextcloud admin user, respectively. The files should each contain a single line with the password. You can e.g. use `openssl rand -base64 32 > creds/db_root` to generate a random password.
4. Protect the credentials: `chmod 600 creds/*`
5. Run `docker compose up --build -d` to start the Nextcloud service. The first startup will take a few minutes.

The Nextcloud Web UI should now be reachable at the VM's external IP (`http://<external_ip>`).
You can log in with the username `admin` and the password from the `creds/nc_admin` file.

## After Setup
### Secure the admin account
1. Add a 2FA method to the admin account in the Nextcloud Web UI
2. Disable the profile in the Nextcloud Web UI

### Customize config
Most config will be set in the `var/www/html/config/config.php` file. To edit it, open a terminal in the Nextcloud container: `docker exec -it -u www-data nextcloud-app-1 /bin/bash`. 
Then use `php occ config:system:set ...` to set the config values. Some recommended changes:

* Always use HTTPS: `php occ config:system:set overwriteprotocol --value=https`
* Set overwrite.cli.url to the public URL: `php occ config:system:set overwrite.cli.url --value=https://nextcloud.spaetschicht.art`
* Configure trusted proxies: `php occ config:system:set trusted_proxies 0 --value=172.16.0.0/12` (adds local proxies to the trusted list)
* Disable demo/template files for new users: `php occ config:system:set skeletondirectory --value=""`
* Configure a maintenance window for cronjobs: `php occ config:system:set maintenance_window_start --type=integer --value=1`
* Set a default phone region: `php occ config:system:set default_phone_region --value=AT`
* Migrate MIME types to the new format: `php occ maintenance:repair --include-expensive`
* Add optional DB indexes: `php occ db:add-missing-indices`

### Set up Nextcloud Office
1. Run `echo JWT_SECRET=$(openssl rand -base64 32) | tee creds/euro-office-secret.env` to create the JWT secret file.
2. Select Nextcloud Office (powered by Euro-Office) in Nextcloud's office suite selection (Apps -> Office & Text).
3. In Administrative Settings -> Nextcloud Office, enter `https://office.nextcloud.spaetschicht.art` as the URL, and the `JWT_SECRET` value as the key.
4. (Optional) Add the OpenDocument formats (odt, ods, odp) to the list of file formats to open with Nextcloud Office in the Web UI settings.
