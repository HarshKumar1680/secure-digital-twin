# IEEE 14-Bus System Architecture

This document explains the physical components of the power grid being simulated in the Secure Digital Twin. You can show this directly to your teacher to explain what the dashboard is protecting.

![IEEE 14-Bus Topology](ieee14_grid_topology.png)

## Component Breakdown

### 1. Buses (Nodes)
*   **What they are:** Sub-stations or electrical junctions where multiple power lines intersect. 
*   **In our system:** There are 14 buses (labeled 0 through 13). 
*   **Vulnerability:** Every single one of these 14 buses is equipped with a Remote Terminal Unit (RTU). The RTUs are the sensors that measure the voltage at that specific location and beam the data back to the control center. **This is what the hacker is attacking.**

### 2. Generators (Power Sources)
*   **What they are:** Power plants (coal, hydro, nuclear, or solar farms) that inject electricity into the grid.
*   **In our system:** 
    *   **Bus 0** is the **Slack Bus** (the main reference power plant that balances the entire grid).
    *   **Buses 1, 2, 5, and 7** have smaller generators (PV buses) that regulate local voltage.

### 3. Loads (Power Consumers)
*   **What they are:** Cities, industrial factories, and residential neighborhoods pulling power *out* of the grid.
*   **In our system:** 11 of the 14 buses have active loads connected to them. The simulated demand of these loads fluctuates naturally over time (which is why the voltage lines on the dashboard constantly wiggle).

### 4. Transmission Lines & Transformers (Edges)
*   **What they are:** The high-voltage physical cables and transformers connecting the buses together. 
*   **In our system:** There are 15 transmission lines and 5 transformers (20 branches total) bridging the 14 buses. 
*   **Cyber-Resilience Mechanism:** Because these physical cables connect the buses, the electrical physics (Ohm's Law and Kirchhoff's Laws) mathematically tie the voltages of Bus A and Bus B together based on the power flowing between them. **If a hacker spoofs the RTU at Bus 2, the Digital Twin looks at the power flowing from Bus 1 and Bus 3, realizes the hacker's numbers are mathematically impossible, and isolates the sensor!**
