# Connect a Linux laptop

[Back to Nodus](../README.md) · [Install and pair](quickstart.md)

This is the setup verified with the MSI Arch laptop, Debian controller, and iPhone. The helper uses your own addresses and normal account.

## Before you start

The controller and its restricted laptop power bridge must already work. **Reachable** means the power agent responded; SSH Terminal is a separate connection.

The laptop needs Python 3, OpenSSH, <code>ip</code>, systemd, and sudo already installed. Key-based SSH from the laptop to the controller must work with a verified host key. Verify a new controller's host-key fingerprint directly on that controller before trusting it. The helper never disables host-key checking.

Keep the laptop and controller on the same LAN and reserve their IP addresses in the router. The phone can reach the controller remotely through Tailscale.

## 1. Run the guided setup on the laptop

Clone this repository, or open your existing checkout:

```sh
git clone https://github.com/Lanciouss/nodus.git
cd nodus
python3 backend/setup-laptop-terminal.py --configure
```

Update an existing checkout through your normal Git workflow first. A private repository requires GitHub access. This helper is in current source; the published 1.0.3 controller archive is unchanged.

Enter the controller SSH address (<code>USER@HOST</code>) and LAN IPv4. The helper detects your laptop username, LAN address, and interface, and uses port 2223. Review its summary, enter <code>y</code>, and complete the sudo prompts locally. Run the outer command as your normal user.

The helper creates a dedicated client key on the controller and a separate laptop shell endpoint. The existing power-only endpoint on port 2222 stays intact. The shell permits only the controller's LAN source address and public-key login as the selected normal user. It disables root login, password login, and forwarding.

If UFW is active, the helper adds a source-, destination-, interface-, and port-specific rule. Other firewall managers need an equivalent rule configured separately. Keys stay on their respective machines; the host public key comes directly from the laptop.

**Access scope:** all phones paired to the controller can use the enabled shell. Commands have the selected laptop account's permissions. Existing terminal sessions briefly disconnect when the controller gateway restarts.

## 2. Open it on the phone

1. Open the paired controller profile in Nodus.
2. In **Devices → +**, choose that controller and its managed **laptop** target, unless already added.
3. After **Verified interactive SSH** in the setup output, open **Laptop → Terminal → Review connection → Connect terminal**.
4. Type <code>whoami</code>. It should return the normal laptop username shown during setup.

No separate laptop API address, fresh pairing code, or password in the app is required.

## Show the Arch Linux logo

The app chooses the logo from OS metadata reported by the power agent. An older agent can be reachable while returning no OS information.

From the repository on the laptop:

```sh
sudo sh backend/install-laptop-os.sh
```

The updater verifies the reviewed old agent's hash, backs it up, adds <code>/etc/os-release</code> metadata, and restarts the agent. It does not change the power commands. Refresh the laptop in Nodus afterward; the Arch logo uses your current theme color. A changed or already upgraded agent is refused rather than overwritten.

## Troubleshooting

| Message or symptom | Next step |
| --- | --- |
| “Configure its SSH target on the controller first” | Finish setup and check for **Verified interactive SSH**. A reference IP in the app does not enable Terminal. |
| Host key verification failed | Verify the controller fingerprint directly before updating your trusted SSH entry. |
| Permission denied (publickey) before setup | Establish normal key-based SSH to the controller first; the power-agent key cannot open a shell. |
| SSH timeout after changing networks | Check reserved LAN addresses, interface, and the source-limited firewall rule. |
| Generic icon after connecting Terminal | Apply the OS-metadata update above. Terminal setup does not upgrade the power agent. |
| OS updater says the agent changed | Compare the installed version with the reviewed source. Keep the backup and hash check. |

The saved public plan is <code>~/nodus-laptop-terminal-setup/plan.json</code>. Rerunning with <code>--configure</code> resumes that plan. Backups are printed under <code>/var/backups/nodus-laptop-terminal-*</code>. Failed activation restores the configuration changed by that step. See the [terminal reference](../backend/TERMINAL_SETUP.md) for manual setup and session limits.
