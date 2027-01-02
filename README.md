<img src="docs/header.svg" alt="arcaneOS" width="100%">

> [!WARNING]
> This is an early alpha, and things will break. The installer erases the PC that you use it on.

arcaneOS turns a spare PC or a virtual machine into a computer for coding agents that work on
[Arcane](https://github.com/getarcaneapp/arcane). It is Ubuntu 26.04 Server with the agents, Docker,
Podman and Arcane's dev tools, and with settings that let agents work alone.

It is a fork of [t3os](https://t3os.dev) by T3 Tools, and most of it is their work. Read
[what is different](#what-is-different-from-t3os).

## Start

**This erases the spare PC.** Open a coding agent on your own computer: T3 Code, Claude Code or
Codex. Paste this:

```text
Set up arcaneOS for me. Run this command, then follow ~/arcaneos/setup/PLAYBOOK.md:
sh -c 'd=$(mktemp -d ~/.arcaneos.XXXXXX) && curl -fsSL https://github.com/kmendell/arcaneos/releases/latest/download/arcaneos.tar.gz | tar xzf - -C "$d" && mv "$d/arcaneos" ~ && rmdir "$d"'
If ~/arcaneos already exists, use that folder.
```

The agent looks at how your computer is set up and shows you one short plan. Say "go", and
it makes the stick, tells you what to press on the PC, and connects everything. Plan 30 to
60 minutes. Most of that is waiting.

The agent needs permission to run commands on your computer. The plan names
each drive that it erases, and has a table of what gets copied to the PC. You can read
[the playbook](setup/PLAYBOOK.md) first.

No agent? [Set it up by hand](docs/setup-by-hand.md).

After that, [daily use](docs/daily-use.md) says how to give it work, watch an agent, update
the PC and [remove arcaneOS](docs/daily-use.md#remove-arcaneos). [Why agents need this](docs/why.md)
has the longer story.

## What it does to the PC

- **It erases the disk.** arcaneOS cannot bring back your old system or files. Never use the
  USB stick to update. It erases the PC again.
- **It gives agents full control.** They can install programs and change every
  setting. `sudo` needs no password.
- **It stays awake,** and it restarts by itself after a crash.
- **It lets you in over SSH, with your key only.** A firewall refuses other new
  connections from the internet. Your own network can open what an agent starts. The
  disk is not encrypted. Read [Security](docs/security.md).
- **It sends no reports about itself.** [See what it does ask for](docs/security.md#what-arcaneos-sends).

It installs normal Ubuntu 26.04 Server with Claude Code, Codex, [T3 Code](https://t3.codes)
and the settings that agents need. It is not a new Linux distribution.

## What is different from t3os

- **Docker and rootless Podman** are there from the start. Their data is on `/home`, because
  the root volume is small.
- **Arcane's dev tools:** golangci-lint, air, git-cliff, the Depot CLI and `gh stack`.
- **The installer asks for a fixed IP address.** Without a key press, it uses DHCP.
- **Only Ethernet, and no Tailscale.** The setup of both is gone, and the workarounds for Wi-Fi cards.
- **The Go build cache** has a compressed volume of its own, where it takes about a quarter of its
  size. On a PC without that volume, it stays below 50 GB, or a quarter of `/home` if that is less.
- **The agents' notes** say how several agents can work on Arcane at the same time.
- **You are the only author of your commits.** Git removes lines that credit Claude or Codex, and
  stops a push that has them.
- **Updates come from this repo.** The install ping and the feedback command are off, because
  they go to the t3os team.

`bin/sync-upstream` merges new changes of t3os, with the names of arcaneOS.

## What you need

- A spare PC with a 64-bit Intel or AMD processor, 8 GB of RAM and 128 GB of disk.
  256 GB or more is better.
- A USB drive of 8 GB or more. It gets erased too.
- A Mac or Linux computer with about 10 GB free, to make the stick. Windows may work
  through WSL2, but nobody has tried it on a real PC.
- An Ethernet cable. arcaneOS does not set up Wi-Fi.
- A Claude or ChatGPT account, or an API key

No spare PC yet? [Try it in a virtual machine](docs/setup-by-hand.md#try-it-in-a-virtual-machine).

## Status and limits

**This is Alpha Release 0.1.4.** It is early, and things will break. It comes from t3os 0.0.9, and
the tests on real PCs below were done with t3os.

Checked on 2026-12-26.

**Tested:** the full install test passes in virtual machines (smallest: 8 GB of RAM and
a 64 GB disk). 0.0.2 was installed on one real PC by
an early tester, and several more installs have finished since then. 0.0.1 was installed over Wi-Fi on a Minisforum mini PC (AMD Ryzen 7 255); its first
start took 10 minutes with no failed steps. Three more mini PCs (AMD Ryzen, Intel Core
Ultra) and two servers run versions from before 0.0.1.

**Not tested:** laptops, older PCs, Intel Macs.

**Does not work:** ARM processors.

- **arcaneOS updates only with your yes.** An agent tells you about a new release and
  [updates the PC](docs/daily-use.md#updates) if you agree. The disk layout stays.
- **No rollback.** An update saves the files that it changes. If an agent breaks the
  system, you repair it or install again.
- **No backup.** Push your work to Git. Everything else is on one disk.
- **No VPS.** The installer needs a network that gives out addresses (DHCP). Many rented
  servers do not have one, and then the first start waits forever.
- **The firewall trusts your own network.** People in the same office or house can open a
  server that an agent starts. [Open a port or turn it off](docs/security.md#the-firewall)
- **No disk encryption.** Whoever takes the PC can read the logins on it.
- **One disk.** The installer picks the largest internal SSD of 60 GB or more, or else
  the largest internal disk. It never picks a USB drive. Disconnect all other disks.
  ERASE does not start while there is more than one. Before
  you connect an old one again, read
  [this catch](#the-pc-does-not-start-with-a-disk-from-an-older-ubuntu).
- **No Wi-Fi.** The PC needs an Ethernet cable.
- **First boot downloads the newest version of each tool.** If one download fails,
  the PC says so on its screen.

Some graphics cards have problems. Read [Known catches](#known-catches)
before you choose a PC.

## Help

Open an [issue](https://github.com/kmendell/arcaneos/issues). Say which PC you have and
what its screen shows. In `~/arcaneos` on your own computer, run
`bin/arcaneos-doctor --share arcaneos` and add what it prints. It hides names and addresses.
Report security problems [in private](SECURITY.md).

## Known catches

Problems that we know about, with checks and commands. **You can point your agent
here.** The commands run on the PC, for example after `ssh arcaneos`. We tested them in a
virtual machine on 2026-12-20. Where no real hardware was tested, the text says so.

### The PC restarts again and again, a few seconds after Linux starts

- **You see:** this on 0.0.6 or older, also in rescue mode. We know it from a Lenovo IdeaPad
  S145 (AMD Ryzen 5 3500U). Its hardware watchdog, which restarts a PC that hangs, is broken.
- **Check:** connect a screen and a keyboard. After a failed start, the GRUB menu stays for 30
  seconds. Press `e`, add a space and `module_blacklist=sp5100_tco,iTCO_wdt` to the end of the
  line that starts with `linux`, and press Ctrl+X. If the PC now stays on, it is this problem.
- **Do:** that was only for one start. Before the next restart, connect with SSH from your
  computer, because the PC's own screen has no password login. Run
  `sudo systemctl disable hw-watchdog-load.service`. Setup also restarts the PC at its end.
- **Open:** newer releases stop by themselves after one bad start. We do not know yet why this
  watchdog fails.

### NVIDIA graphics cards have no driver

- **You see:** programs cannot use the card. After you install only the driver,
  `modinfo nvidia` still says `Module nvidia not found`.
- **Check:** `lspci -nn | grep -i nvidia` prints a line, and `uname -r` starts with 7.3.
- **Do:** install the driver together with Ubuntu's ready-made modules for Linux 7.0 and 7.3:

  ```sh
  sudo apt-get update
  sudo apt-get install -y linux-modules-nvidia-620-open-generic linux-modules-nvidia-620-open-generic-hwe-26.04-edge nvidia-driver-620-open && sudo reboot
  ```

  This driver is for GTX 16, RTX 20 and newer cards. For GTX 750, GTX 9 and GTX 10 cards,
  write `580` in place of `620-open` in all three package names.

  An automatic update can bring a kernel before its modules. Run this again, and if
  `modinfo nvidia` still fails, try later. Until then,
  [use Linux 7.0](#use-linux-70-instead-of-73).
- **Open:** `580` works on a GTX 1060 with Linux 7.3 and Secure Boot on. Nobody has tested
  `620-open` with a real card, or either driver with Linux 7.0.

### A browser does not start inside `bwrap`

- **You see:** `No usable sandbox!` from Playwright's Chromium, or
  `The SUID sandbox helper binary was found, but is not configured correctly` from Chrome.
  This happens inside a sandbox that an agent made with `bwrap`.
- **Check:** `bwrap --dev-bind / / --unshare-user unshare -Ur true` says
  `Operation not permitted`.
- **Do:** start the browser outside of `bwrap`, for example with the `desktop` tools or in
  Full access mode. Or turn off the rule of Ubuntu that blocks it:

  ```sh
  sudo ln -s /etc/apparmor.d/bwrap-userns-restrict /etc/apparmor.d/disable/
  sudo apparmor_parser -R /etc/apparmor.d/bwrap-userns-restrict
  ```

  To turn it on again, delete that link in `disable/` and run
  `sudo apparmor_parser -r /etc/apparmor.d/bwrap-userns-restrict`.
- **Open:** arcaneOS does not turn it off by itself.

### The PC stays off after a power cut

- **You see:** the power is back, and the PC is not.
- **Check:** Linux cannot read this setting. Look in the firmware setup.
- **Do:** connect a screen and a keyboard, and run
  `sudo systemctl reboot --firmware-setup`. The PC restarts into its firmware setup. Turn
  on "restore on AC power loss" or a similar name.

### The PC does not start with a disk from an older Ubuntu

- **You see:** you connected a disk with an older Ubuntu Server or arcaneOS on it, and now the
  PC does not start.
- **Check:** its screen says `VG name ubuntu-vg is used by VGs`, and the last line counts
  up and says `no limit`.
- **Do:** turn the PC off and disconnect that disk. The PC starts again, and nothing is
  lost. To use the old disk, change the name on it first. Start the PC, and connect the
  disk with a USB adapter while the PC runs. Find its part with `LVM2_member`, here
  `sda3`. Do not take the one with `/` below it. That is the disk of the PC.

  ```sh
  lsblk -o NAME,SIZE,MODEL,FSTYPE,MOUNTPOINTS
  sudo vgrename $(sudo pvs --noheadings -o vg_uuid /dev/sda3) old-disk
  sudo vgchange -ay old-disk
  sudo lvs old-disk
  sudo mount /dev/old-disk/home /mnt
  ```

  `lvs` lists what you can mount. Many disks have only `ubuntu-lv`. After this, the disk
  can stay connected, also inside the PC.
- **Open:** both systems use the name `ubuntu-vg`. A later release can give arcaneOS its own.

### `arcaneos.local` stops working

- **You see:** the PC does not answer as `arcaneos.local` after a restart. Its address
  still works.
- **Check:** `systemctl status avahi-daemon | grep running` shows the name with a number,
  such as `[arcaneos-2.local]`.
- **Do:** `sudo systemctl restart avahi-daemon`, or use `arcaneos-2.local` until the next
  restart.
- **Open:** Avahi takes its own packet for another PC with the same name. It is rare. A
  later release can prevent it.

### T3 Code says that the tunnel address did not resolve

- **You see:** the PC looks offline in T3 Code, but SSH works.
- **Check:** `t3 connect status` says `missing from public DNS`.
- **Do:** wait. T3 Code 0.1.18 and newer repairs this by itself: it asks for the address
  again after 5 minutes, and it can take 30 more to appear everywhere. If it stays away, turn
  T3 Connect off and on in Settings. If you have only SSH, run `t3 connect link` and then
  `t3 service restart`. If `t3 service status` shows an older version or `restart-pending`,
  run `t3 update --yes`. A restart and an update both stop running agent turns.
- **Open:** nobody knows yet why the address disappears.

### `apt-get update` fails and names `stonking`

- **You see:** some time after July 15, 2027, `sudo apt-get update` fails. Then agents
  cannot install packages.
- **Check:** the error names `stonking`. That is Ubuntu 26.10, where Linux 7.3 comes from.
  Ubuntu removes its archive after its end.
- **Do:** delete that source. By then Ubuntu 26.04 has its own newer kernel, and apt picks
  the newest version by itself.

  ```sh
  sudo rm /etc/apt/sources.list.d/arcaneos-kernel.sources /etc/apt/preferences.d/arcaneos-kernel
  sudo apt-get update
  ```

### The doctor prints warnings on a healthy PC

A `WARN` for `sandbox.harness` is normal. Claude Code and Codex ask for permission when you
start them over SSH. In T3 Code you choose this for each thread. Look at all other lines.

### Use Linux 7.0 instead of 7.3

arcaneOS starts Linux 7.3, because new PCs need it. Ubuntu's own Linux 7.0 is installed too.

**Try it.** This counts for one start. `uname -r` then begins with 7.0. The next restart
goes back to 7.3.

```sh
v=$(ls /boot/vmlinuz-7.0.* | sort -V | tail -n 1 | sed 's|.*/vmlinuz-||')
sudo grub-reboot "Advanced options for Ubuntu>Ubuntu, with Linux $v" && sudo reboot
```

**Stay on it.** Run this while Linux 7.0 is running. Ubuntu keeps updating 7.0.

```sh
sudo apt-get purge -y linux-image-generic-hwe-26.04-edge 'linux-image-7.3*' 'linux-modules-7.3*' 'linux-main-modules-*-7.3*'
sudo reboot
```

**Go back to the newest kernel.** With an NVIDIA driver, use the next command instead.

```sh
sudo apt-get update && sudo apt-get install -y linux-image-generic-hwe-26.04-edge && sudo reboot
```

**Go back with the [NVIDIA driver](#nvidia-graphics-cards-have-no-driver).** Ubuntu's newest
7.3 can be ahead of its NVIDIA modules. This asks for the modules of exactly that kernel. If
Ubuntu does not have them yet, it says `Unable to locate package` and installs nothing. Stay on
7.0 then, and try again in some weeks. If you used `580`, write it in place of `620-open`.

```sh
sudo apt-get update
v=$(apt-cache depends linux-image-generic-hwe-26.04-edge | sed -n 's/.*Depends: linux-image-//p')
sudo apt-get install -y linux-image-generic-hwe-26.04-edge "linux-modules-nvidia-620-open-$v" linux-modules-nvidia-620-open-generic-hwe-26.04-edge && sudo reboot
```

We tested this only with Ubuntu's package lists, not on a PC with an NVIDIA card.

## License

[MIT](LICENSE). arcaneOS is a set of scripts. Your computer builds the installer from
Ubuntu and a file of packages from Ubuntu, GitHub and Docker, which comes with each
release. Your PC downloads Claude Code, Codex, Chrome and the other tools from
their makers. Their terms apply to you. Ubuntu is a trademark of Canonical. arcaneOS is
not made or endorsed by Canonical, Anthropic, OpenAI or Google.
