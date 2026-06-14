"""
Neo4j graph operations
"""
from typing import List, Dict, Optional, Any
from neo4j import AsyncGraphDatabase

from backend.models.graph import EntityNode, Relationship


class CrimeGraphBuilder:
    """
    Neo4j graph database operations
    """
    
    def __init__(self, driver: AsyncGraphDatabase):
        self.driver = driver
            
    async def create_entity(self, entity: EntityNode) -> str:
        """
        Create or merge an entity node
        """
        import uuid
        
        props = entity.properties.copy()
        props['node_type'] = entity.node_type
        
        if not entity.node_id:
            entity.node_id = str(uuid.uuid4())
        props['id'] = entity.node_id
        
        # Build Cypher query dynamically
        prop_keys = ', '.join([f"{k}: ${k}" for k in props.keys()])
        
        query = f"""
        MERGE (n:{entity.node_type} {{id: $id}})
        SET n += {{{prop_keys}}}
        RETURN n.id as node_id
        """
        
        async with self.driver.session() as session:
            result = await session.run(query, **props)
            record = await result.single()
            return record["node_id"]
    
    async def create_relationship(self, rel: Relationship) -> bool:
        """
        Create relationship between two nodes
        """
        async with self.driver.session() as session:
            query = f"""
            MATCH (a), (b)
            WHERE a.id = $source_id AND b.id = $target_id
            MERGE (a)-[r:{rel.rel_type}]->(b)
            SET r += $props
            RETURN r
            """
            
            result = await session.run(
                query,
                source_id=rel.source_id,
                target_id=rel.target_id,
                props={
                    **rel.properties,
                    "confidence": rel.confidence,
                    "evidence": rel.evidence,
                    "discovered_at": rel.discovered_at.isoformat()
                }
            )
            return await result.single() is not None
    
    async def find_syndicates(self, min_connections: int = 3) -> List[Dict]:
        """
        Detect criminal syndicates using community detection
        """
        async with self.driver.session() as session:
            # Find tightly connected clusters
            query = """
            MATCH (p:Person)-[:KNOWS|TRANSACTED_WITH*1..3]-(other:Person)
            WITH p, collect(DISTINCT other) as connections
            WHERE size(connections) >= $min_conn
            RETURN p.id as person_id, 
                   p.name as name,
                   size(connections) as connection_count,
                   [x in connections | x.id] as connected_ids
            ORDER BY connection_count DESC
            """
            
            result = await session.run(query, min_conn=min_connections)
            records = []
            async for record in result:
                records.append(dict(record))
            return records
    
    async def get_network_graph(self, center_node_id: str, depth: int = 2) -> Dict:
        """
        Get subgraph for visualization
        """
        async with self.driver.session() as session:
            query = f"""
            MATCH path = (center)-[*1..{depth}]-(connected)
            WHERE center.id = $center_id
            RETURN center, nodes(path) as nodes, relationships(path) as rels
            """
            
            result = await session.run(query, center_id=center_node_id)
            
            nodes = {}
            edges = []
            
            async for record in result:
                # Add center node
                center = record["center"]
                nodes[center["id"]] = {
                    "id": center["id"],
                    "label": center.get("name", center.get("username", center["id"])),
                    "group": center.get("node_type", "Unknown"),
                    "title": str(dict(center))
                }
                
                # Add connected nodes
                for node in record["nodes"]:
                    if node["id"] not in nodes:
                        nodes[node["id"]] = {
                            "id": node["id"],
                            "label": node.get("name", node.get("username", node["id"])),
                            "group": node.get("node_type", "Unknown"),
                            "title": str(dict(node))
                        }
                
                # Add edges
                for rel in record["rels"]:
                    start_id = rel.start_node["id"]
                    end_id = rel.end_node["id"]
                    if start_id != end_id:  # Avoid self-loops in visualization
                        edges.append({
                            "from": start_id,
                            "to": end_id,
                            "label": rel.type,
                            "title": str(dict(rel))
                        })
            
            # Remove duplicate edges
            seen_edges = set()
            unique_edges = []
            for edge in edges:
                edge_key = (edge["from"], edge["to"], edge["label"])
                if edge_key not in seen_edges:
                    seen_edges.add(edge_key)
                    unique_edges.append(edge)
            
            return {
                "nodes": list(nodes.values()),
                "edges": unique_edges
            }
    
    async def shortest_path(self, source_id: str, target_id: str) -> Optional[Dict]:
        """
        Find shortest path between two entities
        """
        async with self.driver.session() as session:
            query = """
            MATCH path = shortestPath(
                (a {id: $source})-[:KNOWS|TRANSACTED_WITH|HAS_IDENTITY*]-(b {id: $target})
            )
            RETURN [node in nodes(path) | {id: node.id, type: node.node_type, name: node.name}] as path_nodes,
                   [rel in relationships(path) | type(rel)] as path_rels,
                   length(path) as path_length
            """
            
            result = await session.run(query, source=source_id, target=target_id)
            record = await result.single()
            
            if record:
                return {
                    "nodes": record["path_nodes"],
                    "relationships": record["path_rels"],
                    "path_length": record["path_length"],
                    "confidence": 1.0
                }
            return None