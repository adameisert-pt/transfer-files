import csv
import io

class DataLoader:
    @staticmethod
    def parse_csv(file_content: bytes) -> tuple[list[int], list[bool]]:
        try:
            content = file_content.decode('utf-8')
            reader = csv.reader(io.StringIO(content))
            tag_values = []
            printed_status = []
            for row in reader:
                # Skip empty lines or rows with no values
                if not row or all(cell.strip() == '' for cell in row):
                    continue
                # Ensure at least one column; second column defaults to '0' if missing or empty
                tag_val = row[0].strip() if row else ''
                print_stat = row[1].strip() if len(row) > 1 and row[1].strip() else '0'
                # Validate tag value
                try:
                    val = float(tag_val)
                    if not val.is_integer():
                        raise ValueError(f"Tag value '{tag_val}' is not an integer")
                    val = int(val)
                except ValueError:
                    raise ValueError(f"Tag value '{tag_val}' is not a valid number")
                if not (0 <= val <= 1023):
                    raise ValueError(f"Tag value {val} out of range: must be between 0 and 1023")
                # Set printed status to '1' if tag value is 0, otherwise validate provided status
                if val == 0:
                    print_stat = '1'
                elif print_stat not in ['0', '1']:
                    raise ValueError(f"Printed status '{print_stat}' must be 0 or 1")
                tag_values.append(val)
                printed_status.append(print_stat == '1')
            if len(tag_values) > 1999:
                raise ValueError("CSV exceeds 1999 tags")
            if len(tag_values) == 0:
                raise ValueError("CSV is empty")
            return tag_values, printed_status
        except Exception as e:
            raise ValueError(f"Invalid CSV: {str(e)}")