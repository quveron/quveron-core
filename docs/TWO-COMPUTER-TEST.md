# Running Quveron on two computers (Windows)

Learning prototype with test coins only. Use a trusted network. Do not forward these ports to the internet.

Tested setup: PC 1 on a LAN cable and PC 2 on Wi-Fi, both behind the same router.

## 1. Prepare both computers

```
git clone https://github.com/quveron/quveron-core.git
cd quveron-core
python -m pip install -r requirements.txt
python tests.py
```

A computer that mines needs its own wallet: `python cli.py wallet`. Never copy or share `wallet.json` or your recovery words.

## 2. Find the address of PC 1

On PC 1 run `ipconfig` and take the **IPv4 Address** of the real adapter (`Ethernet adapter Ethernet` or `Wi-Fi`).

Do **not** use the address of a virtual adapter such as WSL or vEthernet (for example `172.x.x.x`). Addresses starting with `169.254` mean the adapter is not connected.

Below, replace `PC1_IP` with that address.

## 3. Start the nodes

PC 1:

```
python node.py run --host 0.0.0.0 --port 8011 --data node1 --mine
```

The output must say `Node on 0.0.0.0:8011`. If it says `127.0.0.1`, other computers cannot connect.

PC 2:

```
python node.py run --port 8012 --data node2 --peer http://PC1_IP:8011
```

Add `--mine` if PC 2 should mine too.

## 4. Check the result

Run on each computer in a second terminal (use port 8012 on PC 2):

```
python node.py status http://127.0.0.1:8011
```

`Blocks mined` should match, or differ by a block or two for a few seconds. A working connection alone does not prove the chains are in sync.

## Troubleshooting

### `TcpTestSucceeded : False`

Test from PC 2 in PowerShell while the node on PC 1 is running:

```
Test-NetConnection PC1_IP -Port 8011
```

If ping works but TCP fails:

1. On PC 1, check that the node is listening: `netstat -ano | findstr :8011`. It should show `0.0.0.0:8011 ... LISTENING`.
2. On PC 1, in PowerShell **as Administrator**, allow the port on private networks only:

   ```
   New-NetFirewallRule -DisplayName "Quveron Node 8011" -Direction Inbound -Protocol TCP -LocalPort 8011 -Action Allow -Profile Private
   ```

   The network must be set to **Private** in Windows settings for this rule to apply.
3. Make sure the router does not use AP or client isolation.

Remove the rule when you finish testing:

```
Remove-NetFirewallRule -DisplayName "Quveron Node 8011"
```

### `WinError 10013` when starting a node

Windows refused the port. Choose another one, for example `--port 18011`, and use it in `--peer` and the firewall rule.

### Blocks are rejected

Check that the clock on both computers is set automatically and that both run the same code version (`git pull`).

## Different networks (not yet tested)

A private VPN such as Tailscale can connect computers in different places without opening router ports. Install it on both, sign in, and use PC 1's VPN address (usually `100.x.x.x`) as `PC1_IP`. The firewall may need to allow the port on the VPN adapter too. Only invite people you trust.
