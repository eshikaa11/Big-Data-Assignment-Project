"""
Comprehensive XML to CSV Extractor for TfL Bus Data
Dynamically extracts ALL available fields from TransXChange XML files
"""

import xml.etree.ElementTree as ET
import csv
import os
from pathlib import Path
from collections import defaultdict
import re
from datetime import datetime

class TransXChangeExtractor:
    def __init__(self, xml_folder):
        self.xml_folder = xml_folder
        self.namespace = {'txc': 'http://www.transxchange.org.uk/'}
        self.all_data = []
        self.field_stats = defaultdict(int)
        self.total_records = 0
        
    def parse_duration(self, duration_str):
        """Convert ISO 8601 duration (PT1M, PT2M30S) to minutes"""
        if not duration_str:
            return None
        try:
            # Remove PT prefix
            duration_str = duration_str.replace('PT', '')
            minutes = 0
            seconds = 0
            
            if 'H' in duration_str:
                parts = duration_str.split('H')
                minutes += int(parts[0]) * 60
                duration_str = parts[1] if len(parts) > 1 else ''
            
            if 'M' in duration_str:
                parts = duration_str.split('M')
                minutes += int(parts[0])
                duration_str = parts[1] if len(parts) > 1 else ''
            
            if 'S' in duration_str:
                seconds = int(duration_str.replace('S', ''))
            
            return round(minutes + seconds / 60.0, 2)
        except:
            return None
    
    def get_text_safe(self, element, path, namespaces=None):
        """Safely extract text from XML element"""
        if element is None:
            return None
        found = element.find(path, namespaces or self.namespace)
        return found.text if found is not None else None
    
    def extract_stop_points(self, root):
        """Extract all stop point information"""
        stops = {}
        stop_points = root.find('.//txc:StopPoints', self.namespace)
        if stop_points is not None:
            for stop in stop_points.findall('.//txc:AnnotatedStopPointRef', self.namespace):
                stop_id = self.get_text_safe(stop, 'txc:StopPointRef')
                if stop_id:
                    stops[stop_id] = {
                        'StopPointRef': stop_id,
                        'CommonName': self.get_text_safe(stop, 'txc:CommonName'),
                        'Indicator': self.get_text_safe(stop, 'txc:Indicator'),
                        'LocalityName': self.get_text_safe(stop, 'txc:LocalityName'),
                        'LocalityQualifier': self.get_text_safe(stop, 'txc:LocalityQualifier'),
                    }
        return stops
    
    def extract_route_links(self, root):
        """Extract route link information (stop-to-stop connections with distances)"""
        route_links = {}
        route_sections = root.find('.//txc:RouteSections', self.namespace)
        if route_sections is not None:
            for route_section in route_sections.findall('.//txc:RouteSection', self.namespace):
                section_id = route_section.get('id')
                for route_link in route_section.findall('.//txc:RouteLink', self.namespace):
                    link_id = route_link.get('id')
                    from_stop = self.get_text_safe(route_link, './/txc:From/txc:StopPointRef')
                    to_stop = self.get_text_safe(route_link, './/txc:To/txc:StopPointRef')
                    distance = self.get_text_safe(route_link, 'txc:Distance')
                    
                    if from_stop and to_stop:
                        route_links[link_id] = {
                            'RouteLinkID': link_id,
                            'RouteSectionID': section_id,
                            'FromStopRef': from_stop,
                            'ToStopRef': to_stop,
                            'Distance_meters': distance,
                        }
        return route_links
    
    def extract_journey_pattern_timing_links(self, root):
        """Extract journey pattern timing links (stop-to-stop with runtime)"""
        timing_links = []
        jp_sections = root.find('.//txc:JourneyPatternSections', self.namespace)
        if jp_sections is not None:
            for jp_section in jp_sections.findall('.//txc:JourneyPatternSection', self.namespace):
                section_id = jp_section.get('id')
                for timing_link in jp_section.findall('.//txc:JourneyPatternTimingLink', self.namespace):
                    link_id = timing_link.get('id')
                    
                    # From stop info
                    from_elem = timing_link.find('.//txc:From', self.namespace)
                    from_stop = self.get_text_safe(from_elem, 'txc:StopPointRef', {})
                    from_seq = from_elem.get('SequenceNumber') if from_elem is not None else None
                    from_activity = self.get_text_safe(from_elem, 'txc:Activity', {})
                    from_timing = self.get_text_safe(from_elem, 'txc:TimingStatus', {})
                    
                    # To stop info
                    to_elem = timing_link.find('.//txc:To', self.namespace)
                    to_stop = self.get_text_safe(to_elem, 'txc:StopPointRef', {})
                    to_seq = to_elem.get('SequenceNumber') if to_elem is not None else None
                    to_activity = self.get_text_safe(to_elem, 'txc:Activity', {})
                    to_timing = self.get_text_safe(to_elem, 'txc:TimingStatus', {})
                    
                    # Runtime and route link
                    runtime = self.get_text_safe(timing_link, 'txc:RunTime')
                    runtime_minutes = self.parse_duration(runtime)
                    route_link_ref = self.get_text_safe(timing_link, 'txc:RouteLinkRef')
                    
                    wait_time = self.get_text_safe(timing_link, 'txc:From/txc:WaitTime')
                    wait_minutes = self.parse_duration(wait_time) if wait_time else None
                    
                    timing_links.append({
                        'JourneyPatternTimingLinkID': link_id,
                        'JourneyPatternSectionID': section_id,
                        'FromStopRef': from_stop,
                        'FromSequence': from_seq,
                        'FromActivity': from_activity,
                        'FromTimingStatus': from_timing,
                        'ToStopRef': to_stop,
                        'ToSequence': to_seq,
                        'ToActivity': to_activity,
                        'ToTimingStatus': to_timing,
                        'RunTime_ISO': runtime,
                        'RunTime_minutes': runtime_minutes,
                        'WaitTime_minutes': wait_minutes,
                        'RouteLinkRef': route_link_ref,
                    })
        return timing_links
    
    def extract_service_info(self, root):
        """Extract service and line information"""
        services = {}
        services_elem = root.find('.//txc:Services', self.namespace)
        if services_elem is not None:
            for service in services_elem.findall('.//txc:Service', self.namespace):
                service_code = self.get_text_safe(service, 'txc:ServiceCode')
                
                # Line information
                line = service.find('.//txc:Line', self.namespace)
                line_name = self.get_text_safe(line, 'txc:LineName') if line is not None else None
                line_id = line.get('id') if line is not None else None
                
                # Descriptions
                outbound_desc = self.get_text_safe(service, './/txc:OutboundDescription/txc:Description')
                inbound_desc = self.get_text_safe(service, './/txc:InboundDescription/txc:Description')
                
                # Operating period
                start_date = self.get_text_safe(service, './/txc:OperatingPeriod/txc:StartDate')
                end_date = self.get_text_safe(service, './/txc:OperatingPeriod/txc:EndDate')
                
                # Mode and other info
                mode = self.get_text_safe(service, 'txc:Mode')
                description = self.get_text_safe(service, 'txc:Description')
                origin = self.get_text_safe(service, './/txc:StandardService/txc:Origin')
                destination = self.get_text_safe(service, './/txc:StandardService/txc:Destination')
                
                services[service_code] = {
                    'ServiceCode': service_code,
                    'LineID': line_id,
                    'LineName': line_name,
                    'OutboundDescription': outbound_desc,
                    'InboundDescription': inbound_desc,
                    'StartDate': start_date,
                    'EndDate': end_date,
                    'Mode': mode,
                    'Description': description,
                    'Origin': origin,
                    'Destination': destination,
                }
        return services
    
    def extract_journey_patterns(self, root):
        """Extract journey pattern information"""
        patterns = {}
        services_elem = root.find('.//txc:Services', self.namespace)
        if services_elem is not None:
            for jp in services_elem.findall('.//txc:JourneyPattern', self.namespace):
                jp_id = jp.get('id')
                
                # Vehicle type info
                vehicle_type_code = self.get_text_safe(jp, './/txc:VehicleType/txc:VehicleTypeCode')
                vehicle_desc = self.get_text_safe(jp, './/txc:VehicleType/txc:Description')
                
                patterns[jp_id] = {
                    'JourneyPatternID': jp_id,
                    'DestinationDisplay': self.get_text_safe(jp, 'txc:DestinationDisplay'),
                    'Direction': self.get_text_safe(jp, 'txc:Direction'),
                    'RouteRef': self.get_text_safe(jp, 'txc:RouteRef'),
                    'JourneyPatternSectionRefs': self.get_text_safe(jp, 'txc:JourneyPatternSectionRefs'),
                    'VehicleTypeCode': vehicle_type_code,
                    'VehicleDescription': vehicle_desc,
                }
        return patterns
    
    def extract_operator_info(self, root):
        """Extract operator information"""
        operators = {}
        operators_elem = root.find('.//txc:Operators', self.namespace)
        if operators_elem is not None:
            for operator in operators_elem.findall('.//txc:Operator', self.namespace):
                op_id = operator.get('id')
                operators[op_id] = {
                    'OperatorID': op_id,
                    'NationalOperatorCode': self.get_text_safe(operator, 'txc:NationalOperatorCode'),
                    'OperatorCode': self.get_text_safe(operator, 'txc:OperatorCode'),
                    'OperatorShortName': self.get_text_safe(operator, 'txc:OperatorShortName'),
                    'OperatorNameOnLicence': self.get_text_safe(operator, 'txc:OperatorNameOnLicence'),
                    'TradingName': self.get_text_safe(operator, 'txc:TradingName'),
                }
        return operators
    
    def extract_vehicle_journeys(self, root):
        """Extract vehicle journey information with departure times"""
        journeys = []
        vj_elem = root.find('.//txc:VehicleJourneys', self.namespace)
        if vj_elem is not None:
            for vj in vj_elem.findall('.//txc:VehicleJourney', self.namespace):
                # Basic journey info
                seq_num = vj.get('SequenceNumber')
                journey_code = self.get_text_safe(vj, 'txc:VehicleJourneyCode')
                private_code = self.get_text_safe(vj, 'txc:PrivateCode')
                service_ref = self.get_text_safe(vj, 'txc:ServiceRef')
                line_ref = self.get_text_safe(vj, 'txc:LineRef')
                jp_ref = self.get_text_safe(vj, 'txc:JourneyPatternRef')
                
                # Timing
                departure_time = self.get_text_safe(vj, 'txc:DepartureTime')
                departure_day_shift = self.get_text_safe(vj, 'txc:DepartureDayShift')
                
                # Operating days
                days_of_week = []
                days_elem = vj.find('.//txc:RegularDayType/txc:DaysOfWeek', self.namespace)
                if days_elem is not None:
                    for day in ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']:
                        if days_elem.find(f'txc:{day}', self.namespace) is not None:
                            days_of_week.append(day[:3])
                
                journeys.append({
                    'VehicleJourneySequence': seq_num,
                    'VehicleJourneyCode': journey_code,
                    'PrivateCode': private_code,
                    'ServiceRef': service_ref,
                    'LineRef': line_ref,
                    'JourneyPatternRef': jp_ref,
                    'DepartureTime': departure_time,
                    'DepartureDayShift': departure_day_shift,
                    'DaysOfWeek': ','.join(days_of_week) if days_of_week else None,
                })
        return journeys
    
    def process_xml_file(self, xml_path):
        """Process a single XML file and extract all data"""
        print(f"\n{'='*80}")
        print(f"Processing: {os.path.basename(xml_path)}")
        print(f"{'='*80}")
        
        try:
            tree = ET.parse(xml_path)
            root = tree.getroot()
            
            filename = os.path.basename(xml_path)
            
            # Extract all components
            stops = self.extract_stop_points(root)
            route_links = self.extract_route_links(root)
            timing_links = self.extract_journey_pattern_timing_links(root)
            services = self.extract_service_info(root)
            journey_patterns = self.extract_journey_patterns(root)
            operators = self.extract_operator_info(root)
            vehicle_journeys = self.extract_vehicle_journeys(root)
            
            print(f"\nExtracted Components:")
            print(f"  • Stop Points: {len(stops)}")
            print(f"  • Route Links (stop-to-stop with distance): {len(route_links)}")
            print(f"  • Timing Links (stop-to-stop with runtime): {len(timing_links)}")
            print(f"  • Services: {len(services)}")
            print(f"  • Journey Patterns: {len(journey_patterns)}")
            print(f"  • Operators: {len(operators)}")
            print(f"  • Vehicle Journeys: {len(vehicle_journeys)}")
            
            # Combine all data into comprehensive records
            # Main focus: timing links with full context
            file_records = 0
            
            for timing_link in timing_links:
                from_stop_ref = timing_link['FromStopRef']
                to_stop_ref = timing_link['ToStopRef']
                route_link_ref = timing_link['RouteLinkRef']
                jp_section_id = timing_link['JourneyPatternSectionID']
                
                # Get stop details
                from_stop = stops.get(from_stop_ref, {})
                to_stop = stops.get(to_stop_ref, {})
                
                # Get route link details (distance)
                route_link = route_links.get(route_link_ref, {})
                
                # Find associated journey pattern
                jp_info = {}
                for jp_id, jp_data in journey_patterns.items():
                    if jp_data.get('JourneyPatternSectionRefs') == jp_section_id:
                        jp_info = jp_data
                        break
                
                # Find associated service
                service_info = next(iter(services.values()), {}) if services else {}
                
                # Find associated operator
                operator_info = next(iter(operators.values()), {}) if operators else {}
                
                # Create comprehensive record
                record = {
                    # File identification
                    'SourceFile': filename,
                    
                    # Timing link info
                    'JourneyPatternTimingLinkID': timing_link['JourneyPatternTimingLinkID'],
                    'JourneyPatternSectionID': timing_link['JourneyPatternSectionID'],
                    
                    # FROM stop details
                    'FromStopRef': from_stop_ref,
                    'FromStopName': from_stop.get('CommonName'),
                    'FromStopIndicator': from_stop.get('Indicator'),
                    'FromStopLocality': from_stop.get('LocalityName'),
                    'FromStopLocalityQualifier': from_stop.get('LocalityQualifier'),
                    'FromSequence': timing_link['FromSequence'],
                    'FromActivity': timing_link['FromActivity'],
                    'FromTimingStatus': timing_link['FromTimingStatus'],
                    
                    # TO stop details
                    'ToStopRef': to_stop_ref,
                    'ToStopName': to_stop.get('CommonName'),
                    'ToStopIndicator': to_stop.get('Indicator'),
                    'ToStopLocality': to_stop.get('LocalityName'),
                    'ToStopLocalityQualifier': to_stop.get('LocalityQualifier'),
                    'ToSequence': timing_link['ToSequence'],
                    'ToActivity': timing_link['ToActivity'],
                    'ToTimingStatus': timing_link['ToTimingStatus'],
                    
                    # Travel time and distance
                    'RunTime_minutes': timing_link['RunTime_minutes'],
                    'RunTime_ISO': timing_link['RunTime_ISO'],
                    'WaitTime_minutes': timing_link['WaitTime_minutes'],
                    'Distance_meters': route_link.get('Distance_meters'),
                    
                    # Route and pattern info
                    'RouteLinkID': route_link.get('RouteLinkID'),
                    'RouteSectionID': route_link.get('RouteSectionID'),
                    'JourneyPatternID': jp_info.get('JourneyPatternID'),
                    'Direction': jp_info.get('Direction'),
                    'DestinationDisplay': jp_info.get('DestinationDisplay'),
                    
                    # Service info
                    'ServiceCode': service_info.get('ServiceCode'),
                    'LineName': service_info.get('LineName'),
                    'LineID': service_info.get('LineID'),
                    'RouteDescription': service_info.get('Description'),
                    'OutboundDescription': service_info.get('OutboundDescription'),
                    'InboundDescription': service_info.get('InboundDescription'),
                    'Origin': service_info.get('Origin'),
                    'Destination': service_info.get('Destination'),
                    'ServiceStartDate': service_info.get('StartDate'),
                    'ServiceEndDate': service_info.get('EndDate'),
                    'Mode': service_info.get('Mode'),
                    
                    # Vehicle info
                    'VehicleTypeCode': jp_info.get('VehicleTypeCode'),
                    'VehicleDescription': jp_info.get('VehicleDescription'),
                    
                    # Operator info
                    'OperatorID': operator_info.get('OperatorID'),
                    'OperatorCode': operator_info.get('OperatorCode'),
                    'OperatorName': operator_info.get('OperatorShortName'),
                    'NationalOperatorCode': operator_info.get('NationalOperatorCode'),
                }
                
                self.all_data.append(record)
                file_records += 1
                
                # Track field statistics
                for key, value in record.items():
                    if value is not None and value != '':
                        self.field_stats[key] += 1
            
            self.total_records += file_records
            print(f"\n✓ Created {file_records} comprehensive stop-to-stop records")
            
            return True
            
        except Exception as e:
            print(f"✗ Error processing {xml_path}: {str(e)}")
            import traceback
            traceback.print_exc()
            return False
    
    def write_csv(self, output_path):
        """Write all extracted data to CSV"""
        if not self.all_data:
            print("\n✗ No data to write!")
            return
        
        # Get all unique fields
        all_fields = set()
        for record in self.all_data:
            all_fields.update(record.keys())
        
        # Sort fields for better readability
        priority_fields = [
            'SourceFile',
            'LineName', 'ServiceCode', 'Direction',
            'FromStopRef', 'FromStopName', 'FromStopLocality',
            'ToStopRef', 'ToStopName', 'ToStopLocality',
            'FromSequence', 'ToSequence',
            'RunTime_minutes', 'Distance_meters',
            'Origin', 'Destination',
        ]
        
        ordered_fields = []
        for field in priority_fields:
            if field in all_fields:
                ordered_fields.append(field)
                all_fields.remove(field)
        
        # Add remaining fields
        ordered_fields.extend(sorted(all_fields))
        
        print(f"\n{'='*80}")
        print(f"Writing CSV with {len(ordered_fields)} columns...")
        print(f"{'='*80}")
        
        with open(output_path, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=ordered_fields)
            writer.writeheader()
            writer.writerows(self.all_data)
        
        print(f"\n✓ Successfully wrote {len(self.all_data)} records to:")
        print(f"  {output_path}")
    
    def print_summary(self):
        """Print extraction summary"""
        print(f"\n{'='*80}")
        print(f"EXTRACTION SUMMARY")
        print(f"{'='*80}")
        print(f"\nTotal Records Extracted: {self.total_records}")
        print(f"\nField Completeness (% of records with data):")
        print(f"{'-'*80}")
        
        # Group fields by category
        categories = {
            'Core Fields': ['LineName', 'FromStopRef', 'ToStopRef', 'FromStopName', 'ToStopName'],
            'Travel Metrics': ['RunTime_minutes', 'Distance_meters', 'WaitTime_minutes'],
            'Stop Details': ['FromStopLocality', 'ToStopLocality', 'FromStopIndicator', 'ToStopIndicator'],
            'Route Info': ['Direction', 'Origin', 'Destination', 'ServiceCode'],
            'Timing': ['FromSequence', 'ToSequence', 'FromTimingStatus', 'ToTimingStatus'],
            'Service Dates': ['ServiceStartDate', 'ServiceEndDate'],
            'Operator': ['OperatorName', 'OperatorCode', 'NationalOperatorCode'],
            'Vehicle': ['VehicleTypeCode', 'VehicleDescription'],
        }
        
        for category, fields in categories.items():
            print(f"\n{category}:")
            for field in fields:
                if field in self.field_stats:
                    count = self.field_stats[field]
                    percentage = (count / self.total_records * 100) if self.total_records > 0 else 0
                    status = '✓' if percentage > 90 else '⚠' if percentage > 50 else '✗'
                    print(f"  {status} {field:30s}: {percentage:5.1f}% ({count:,} records)")
        
        print(f"\n{'-'*80}")
        print(f"\nKey Metrics for ML Travel Time Prediction:")
        
        # Calculate readiness
        critical_fields = ['FromStopRef', 'ToStopRef', 'RunTime_minutes']
        critical_complete = all(
            (self.field_stats.get(f, 0) / self.total_records * 100) > 90 
            for f in critical_fields
        ) if self.total_records > 0 else False
        
        print(f"  Stop-to-Stop Structure: {'✓ READY' if critical_complete else '✗ INCOMPLETE'}")
        print(f"  Distance Data: {self.field_stats.get('Distance_meters', 0):,} records")
        print(f"  Runtime Data: {self.field_stats.get('RunTime_minutes', 0):,} records")
        
        if self.total_records > 0:
            avg_distance_coverage = (self.field_stats.get('Distance_meters', 0) / self.total_records * 100)
            avg_runtime_coverage = (self.field_stats.get('RunTime_minutes', 0) / self.total_records * 100)
            
            print(f"\n  Data Coverage:")
            print(f"    Distance: {avg_distance_coverage:.1f}%")
            print(f"    Runtime:  {avg_runtime_coverage:.1f}%")
            
            if avg_runtime_coverage > 90:
                print(f"\n  ✓ EXCELLENT - Data is well-suited for ML travel time prediction!")
            elif avg_runtime_coverage > 70:
                print(f"\n  ⚠ GOOD - Data can be used for ML with some limitations")
            else:
                print(f"\n  ⚠ LIMITED - Consider supplementing with additional data")
        
        print(f"\n{'='*80}\n")


def main():
    # Configuration
    xml_folder = "/Users/eshika/Desktop/Big_Data_Assignment/Metroline_TfL_9w6A35W"
    output_csv = "/Users/eshika/Desktop/Big_Data_Assignment/tfl_bus_data_comprehensive.csv"
    
    print(f"\n{'='*80}")
    print(f"TfL Bus Data - Comprehensive XML to CSV Extractor")
    print(f"{'='*80}")
    print(f"\nSource Folder: {xml_folder}")
    print(f"Output CSV: {output_csv}")
    
    # Initialize extractor
    extractor = TransXChangeExtractor(xml_folder)
    
    # Find all XML files
    xml_files = list(Path(xml_folder).glob("*.xml"))
    print(f"\nFound {len(xml_files)} XML files to process")
    
    # Process each file
    successful = 0
    for xml_file in xml_files:
        if extractor.process_xml_file(str(xml_file)):
            successful += 1
    
    # Write combined CSV
    if extractor.all_data:
        extractor.write_csv(output_csv)
        extractor.print_summary()
        
        print(f"{'='*80}")
        print(f"PROCESSING COMPLETE")
        print(f"{'='*80}")
        print(f"  Files Processed: {successful}/{len(xml_files)}")
        print(f"  Total Records: {extractor.total_records:,}")
        print(f"  Output File: {output_csv}")
        print(f"{'='*80}\n")
    else:
        print("\n✗ No data extracted from any files!")


if __name__ == "__main__":
    main()
