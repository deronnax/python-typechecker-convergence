class ModelMeta:
    not_a_field: str

    def __init__(self, *args, **kwargs) -> None:
        self.not_a_field: str = 'not a field'
